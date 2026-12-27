#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 東京モノレール 時刻表爬蟲（駅探 ekitan.com → raw/raw_timetable.json、raw_dates.json）

1. 每站一頁 × 平日/休日，以 tx 串出每班車的發車時刻與種別（ekitan.collect_lines）。
2. 列車頁每種（種別、最後一個發車站、行先）只抽查幾班，用來推算終點與昭和島的到達時刻。
3. 逐日掃描（?dt=YYYYMMDD）能涵蓋所有列車的兩個站 → 每班車的行駛日；代表日沒有的車另抓列車頁。

單線程、每秒最多兩次；一遇到 403/429 就停（進度已存檔，三天內重跑會接續）。全部約 200 頁、兩分鐘。
用法：py data/Japan/Tokyo_Monorail/script/timetable.py
"""
import json
import sys
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402

ekitan.INTERVAL = 0.5
ekitan.COOLDOWNS = ()        # 被擋就停，不自動重試

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
LINES = {"12700": "東京モノレール"}
RENAME = {"モノレール浜松町": "浜松町"}       # 拓樸站名 → 駅探站名
HUBS = ["天王洲アイル", "羽田空港第3ターミナル"]    # 普通・区間快速 都停前者，空港快速 停後者
SAMPLES = 3


def names():
    return {RENAME.get(n, n) for n in ekitan.topo_names(JSON_DIR)}


def dump(name, obj):
    (RAW_DIR / name).write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def tail(tx):
    return tx.split("-")[-1]


def signature(tx, deps):
    """tx 中段是流水號，駅探換資料時會變 → 以番号＋在 HUBS 的時刻、種別認車"""
    return tail(tx), frozenset((n, d % 1440, typ) for d, n, typ in deps if n in HUBS)


def train_page(pages, key, url):
    def load():
        html = ekitan.get(ekitan.BASE + url)
        return ekitan.parse_train(html) if html else None
    page = pages.fetch(key, load)
    if not page or len(page["stops"]) < 2:
        sys.exit(f"❌ 列車頁無法解析 {url}，不寫檔；重跑會接續")
    return page


def main():
    pages = ekitan.PageCache(RAW_DIR / "raw_timetable.json.partial.jsonl")
    trains = ekitan.collect_lines(pages, LINES, names())
    if ekitan.FAILS or not all(trains.values()):
        sys.exit(f"❌ 站頁抓取失敗，不寫檔：{ekitan.FAILS[:3]}")

    # 代表日的車＋抽查列車頁
    raw, sampled, known = {}, Counter(), {}
    for day, ts in trains.items():
        raw[day] = []
        for key, t in ts.items():
            tx = key.split("|")[1]
            r = {"tx": tx, "dest": t["dest"], "deps": t["deps"]}
            sig = signature(tx, t["deps"])
            if not sig[1]:
                sys.exit(f"❌ {tx} 不停 {HUBS}，逐日掃描會漏掉")
            known.setdefault(sig, r)
            kind = (t["deps"][0][2], t["deps"][-1][1], t["dest"])
            sampled[kind] += 1
            if sampled[kind] <= SAMPLES:
                r["stops"] = train_page(pages, f"{day}|{key}", t["url"])["stops"]
            raw[day].append(r)

    # 逐日掃描
    station = {}
    for name, p in pages.fetch("line|12700", lambda: None):
        station.setdefault(name, p)
    days = [ekitan.TODAY + timedelta(days=i) for i in range((ekitan.PUBLISHED_UNTIL - ekitan.TODAY).days + 1)]
    print(f"📅 {days[0]}～{days[-1]}：{len(days)} 天 × {len(HUBS)} 頁", flush=True)
    run, new = defaultdict(set), {}
    for i, d in enumerate(days):
        seen = defaultdict(list)
        for hub in HUBS:
            rows = pages.fetch(f"{station[hub]}|{d:%Y%m%d}", lambda: ekitan.station_page(station[hub], dt=d))
            if not rows:
                sys.exit(f"❌ {d} {hub} 抓取失敗，不寫檔（少一頁會誤判成停駛）；重跑會接續")
            for tx, dep, typ, dest, url in rows:
                seen[tx].append((dep, hub, typ, dest, url))
        for tx, rows in seen.items():
            sig = signature(tx, [r[:3] for r in rows])
            if sig not in known:
                new[sig] = known[sig] = {"tx": tx, "dest": rows[0][3], "type": rows[0][2], "url": rows[0][4]}
            run[known[sig]["tx"]].add(i)
    for r in new.values():
        r["stops"] = train_page(pages, f"train|{r['tx']}", r.pop("url"))["stops"]

    dump("raw_timetable.json", raw)
    dump("raw_dates.json", {"dates": [d.isoformat() for d in days],
                            "run": {tx: "".join("1" if i in on else "0" for i in range(len(days))) for tx, on in sorted(run.items())},
                            "extra": list(new.values())})
    pages.done()
    gone = {r["tx"] for r in known.values()} - set(run)
    print(f"✅ 平日 {len(raw['weekday'])}／休日 {len(raw['holiday'])} 班；代表日沒有的 {len(new)} 班；期間內沒出現的 {len(gone)} 班 {sorted(gone)[:5]}")


if __name__ == "__main__":
    main()
