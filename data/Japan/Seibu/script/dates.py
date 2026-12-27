#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dates.py — 西武鉄道 逐日掃描（駅探 ?dt=YYYYMMDD）→ raw/raw_dates.json

raw_timetable.json 的平日／休日頁只列某一個代表日，會混進只在特定日開的車（西武園ゆうえんち 的臨時車），
也漏掉其他日子的臨時車。這裡挑出能涵蓋所有列車的最少幾個站，逐日看哪些車有開；代表日沒有的車另抓列車頁。

輸出 {"dates": [...], "run": {tx: "1101…"（對應 dates）}, "extra": [與 raw_timetable.json 同格式的列車]}。
單線程、每秒最多兩次；一遇到 403/429 就停（進度已存檔，三天內重跑會接續）。
用法：py data/Japan/Seibu/script/dates.py（在 timetable.py 之後）
"""
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(Path(__file__).parent))
import ekitan   # noqa: E402
from timetable import JSON_DIR, RAW_DIR, LINES   # noqa: E402  （同時設定請求間隔與被擋就停）

TEMP_STOPS = [("秩父線", "芦ケ久保")]          # 特急在部分日子臨時停車的站（官網公告），不在挑出的站裡就另外加掃


def page_of(path, query):
    """→ [[tx, 發車分鐘, 種別, 行先, 網址]]；沒有列車的頁也要存，所以包一層"""
    html = ekitan.get(f"{ekitan.BASE}{path}?{query}")
    if html is None:
        return None
    out = []
    for a in ekitan.BeautifulSoup(html, "html.parser").select("a[href*='/railway/train?']"):
        li = a.find_parent("li")
        h, m = re.search(r"departure=(\d{2})(\d{2})", a["href"]).groups()
        out.append([re.search(r"tx=([^&]+)", a["href"])[1], int(h) * 60 + int(m),
                    (li.get("data-tr-type") or "").strip(), (li.get("data-dest") or "").strip(), a["href"]])
    return {"rows": out}


def main():
    names = ekitan.topo_names(JSON_DIR)
    raw = json.loads((RAW_DIR / "raw_timetable.json").read_text(encoding="utf-8"))
    holidays = set(json.loads((ROOT / "data/Japan/holidays_yearend.json").read_text(encoding="utf-8")))
    pages = ekitan.PageCache(RAW_DIR / "raw_dates.json.partial.jsonl")
    station = {}                                   # (線, 站) → 方向頁
    for lid, line in LINES.items():
        for name, p in pages.fetch(f"line|{lid}", lambda: ekitan.named_direction_links(lid, names)) or []:
            station.setdefault((line, name), p)

    # 貪婪挑站：每次挑列出最多「還沒涵蓋」的列車的站頁
    at = defaultdict(set)
    known = {}                                     # tx → 列車（平日、休日內容相同的才會同 tx）
    for rs in raw.values():
        for r in rs:
            known[r["tx"]] = r
            for _, n, _ in r["deps"]:
                at[r["line"], n].add(r["tx"])
    left, hubs = set(known), []
    while left:
        best = max(sorted(at), key=lambda k: len(at[k] & left))
        if not at[best] & left:
            break
        hubs.append(best)
        left -= at[best]
    hubs += [h for h in TEMP_STOPS if h not in hubs]
    days = [ekitan.TODAY + timedelta(days=i) for i in range((ekitan.PUBLISHED_UNTIL - ekitan.TODAY).days + 1)]
    print(f"📅 {days[0]}～{days[-1]}：{len(days)} 天 × {len(hubs)} 頁 {hubs}", flush=True)

    # tx 中段是流水號，駅探換一批資料就整批改變 → 以番号＋在各掃描站的時刻、種別、行先認車
    line_of, hubset = {lid[:-1]: line for lid, line in LINES.items()}, set(hubs)
    same = {day: {} for day in raw}                # 休日先找休日的紀錄
    for day, rs in raw.items():
        for r in rs:
            sig = frozenset((n, d % 1440, typ, r["dest"]) for d, n, typ in r["deps"] if (r["line"], n) in hubset)
            same[day].setdefault((r["line"], r["tx"].split("-")[-1], sig), r["tx"])
    run, new = defaultdict(set), {}
    for i, d in enumerate(days):
        seen = defaultdict(list)                   # tx → 當天在各掃描站的紀錄
        for line, name in hubs:
            p = station[line, name]
            got = pages.fetch(f"{p}|{d:%Y%m%d}", lambda: page_of(p, f"dt={d:%Y%m%d}"))
            if got is None:
                sys.exit(f"❌ {d} {line} {name} 抓取失敗，不寫檔（少一頁會誤判成停駛）；重跑會接續")
            for tx, dep, typ, dest, url in got["rows"]:
                if line_of.get(tx[:4]) == line:
                    seen[tx].append((name, dep, typ, dest, url))
        day = "holiday" if d.weekday() >= 5 or d.isoformat() in holidays else "weekday"
        for tx, rows in seen.items():
            key = (line_of[tx[:4]], tx.split("-")[-1], frozenset(r[:4] for r in rows))
            old = same[day].get(key)
            if old is None:
                t = new.setdefault((day, *key), {"tx": tx, "dest": rows[0][3], "url": rows[0][4],
                                                 "deps": sorted((r[1] + 1440 if r[1] < 180 else r[1], r[0], r[2]) for r in rows)})
                old = t["tx"]
            run[old].add(i)
        if i % 10 == 0:
            print(f"  {d}｜列車 {len(run)}（代表日沒有的 {len(new)}）", flush=True)

    extra = []
    for t in sorted({t["tx"]: t for t in new.values()}.values(), key=lambda t: t["tx"]):
        def load():
            html = ekitan.get(ekitan.BASE + t["url"])
            return ekitan.parse_train(html) if html else None
        page = pages.fetch(f"train|{t['tx']}", load)
        if not page or len(page["stops"]) < 2:
            sys.exit(f"❌ 列車頁無法解析 {t['url']}")
        extra.append({"line": line_of[t["tx"][:4]], "tx": t["tx"], "dest": t["dest"], "deps": t["deps"],
                      "stops": page["stops"], "type": page["type"], "opday": page["opday"]})
    (RAW_DIR / "raw_dates.json").write_text(json.dumps(
        {"dates": [d.isoformat() for d in days],
         "run": {tx: "".join("1" if i in on else "0" for i in range(len(days))) for tx, on in sorted(run.items())},
         "extra": extra}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    pages.done()
    gone = set(known) - set(run)
    print(f"✅ {len(run)} 筆，其中代表日沒有的 {len(extra)} 筆 {dict(Counter(e['line'] for e in extra))}；"
          f"代表日有、期間內沒出現的 {len(gone)} 筆 {sorted(gone)[:5]}")


if __name__ == "__main__":
    main()
