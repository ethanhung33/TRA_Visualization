#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 東海道・山陽・九州・西九州新幹線時刻表爬蟲（駅探 ekitan.com）

2026-12 起 navitime 連不上（一律 403），改用駅探。

新幹線幾乎每天開的臨時車都不同，而駅探的 ?dw=0 / ?dw=2 只列「某一個代表日」的班次，
照 tools/ekitan.py 的 scrape() 抓會漏掉大半臨時のぞみ。改用 ?dt=YYYYMMDD：
  1. 逐日掃描 HUBS 各方向頁 → 每班車（tx）實際出現在哪些日期（不必解析「運転日」文字）
  2. 每個 tx 的列車頁只抓一次 → 各站時刻
  3. 用 dw=0 / dw=2 掃全部車站，檢查 HUBS 有沒有漏掉的車（有漏就中止、不寫檔）

輸出 raw/raw_timetable.json：
  {"dates": [掃描的日期], "trains": [{no, tx, type, dest, line, opday, stops, run:[行駛日]}]}

用法：py .../timetable.py [--until 2027-02-28] [--workers 4]
  --until 預設 2027-02-28（駅探目前公布臨時車的最後一天），已過期則為今天起 60 天。
"""
import re
import sys
import json
import argparse
from datetime import date, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
RAW_DIR.mkdir(exist_ok=True)

# 直通車會出現在多條路線，以 tx 去重
LINES = {
    "600": "東海道・山陽新幹線", "700": "東海道・山陽・九州新幹線",
    "900": "山陽・九州新幹線", "1100": "西九州新幹線",
}
# 每班車至少從其中一站發車（方向頁不列終點站到達的車）
HUBS = {"東京", "新横浜", "名古屋", "岐阜羽島", "新大阪", "岡山", "広島", "新山口", "小倉",
        "博多", "新鳥栖", "熊本", "川内", "武雄温泉", "諫早", "長崎"}
PUBLISHED_UNTIL = ekitan.PUBLISHED_UNTIL


def links(path, query):
    """方向頁 → {tx: 列車頁網址}；抓取失敗回傳 None。"""
    html = ekitan.get(f"{ekitan.BASE}{path}?{query}")
    if html is None:
        return None
    out = {}
    for u in re.findall(r'(/timetable/railway/train\?[^"\']+)', html):
        u = u.replace("&amp;", "&")
        out[re.search(r"tx=([^&]+)", u).group(1)] = u
    return out


def die(msg):
    print(f"❌ {msg}，不寫檔")
    sys.exit(1)


def main():
    today = date.today()
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", type=date.fromisoformat,
                    default=PUBLISHED_UNTIL if PUBLISHED_UNTIL > today else today + timedelta(days=60))
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    if args.until < today:
        die("--until 早於今天")
    dates = [today + timedelta(days=i) for i in range((args.until - today).days + 1)]

    names = ekitan.topo_names(JSON_DIR)
    every, hubs = set(), set()
    for lid, desc in LINES.items():
        d = ekitan.direction_links(lid, names)
        every.update(d)
        hubs.update(ekitan.direction_links(lid, HUBS))
        print(f"  {lid} {desc}: {len(d)} 方向頁")
    if ekitan.FAILS or not hubs:
        die("路線頁抓取失敗")

    run, url = {}, {}
    with ThreadPoolExecutor(args.workers) as ex:
        jobs = [(d, p) for d in dates for p in sorted(hubs)]
        print(f"📅 {dates[0]} – {dates[-1]}（{len(dates)} 天 × {len(hubs)} 頁）", flush=True)
        for i, ((d, _), got) in enumerate(zip(jobs, ex.map(
                lambda j: links(j[1], f"dt={j[0]:%Y%m%d}"), jobs)), 1):
            for tx, u in (got or {}).items():
                run.setdefault(tx, set()).add(d.isoformat())
                url.setdefault(tx, u)
            if i % 200 == 0:
                print(f"  逐日頁 {i}/{len(jobs)}｜列車 {len(run)}", flush=True)
        # 少一頁就會把那天的車誤判成停駛
        if ekitan.FAILS:
            die(f"{len(ekitan.FAILS)} 頁抓取失敗 {ekitan.FAILS[:3]}")
        empty = [d.isoformat() for d in dates if not any(d.isoformat() in r for r in run.values())]
        if empty:
            die(f"這些日期沒有任何列車 {empty[:5]}")

        missed = set()
        for got in ex.map(lambda j: links(*j), [(p, q) for p in sorted(every) for q in ("dw=0", "dw=2")]):
            missed |= set(got or {}) - set(run)
        if missed:
            die(f"{len(missed)} 班不經過任何 HUBS 或已不在掃描期間 {sorted(missed)[:10]}")

        print(f"🚆 {len(run)} 班", flush=True)
        trains = []
        txs = sorted(run)
        for i, (tx, html) in enumerate(zip(txs, ex.map(lambda t: ekitan.get(ekitan.BASE + url[t]), txs)), 1):
            t = ekitan.parse_train(html) if html else {"stops": []}
            if len(t["stops"]) < 2:
                die(f"列車頁無法解析 {url[tx]}")
            trains.append({**t, "no": tx.split("-")[-1], "tx": tx, "run": sorted(run[tx])})
            if i % 300 == 0:
                print(f"  列車頁 {i}/{len(txs)}", flush=True)

    with open(RAW_DIR / "raw_timetable.json", "w", encoding="utf-8") as f:
        json.dump({"dates": [d.isoformat() for d in dates], "trains": trains}, f, ensure_ascii=False)
    print(f"✅ {len(trains)} 班 → {RAW_DIR / 'raw_timetable.json'}")


if __name__ == "__main__":
    main()
