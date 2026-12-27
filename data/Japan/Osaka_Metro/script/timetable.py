#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 大阪メトロ 時刻表爬蟲（駅探 ekitan.com → raw/raw_timetable.json、raw_event.json）

1. 每條線每站一頁 × 平日/休日，以 tx 串出每班車的發車時刻（ekitan.collect_lines）。
   抓 DATES 指定的日期，不用駅探的平日／休日頁：那只是某一個代表日，碰到新電車的活動日就會抓到臨時班表。
2. 御堂筋線往北大阪急行、或從江坂發車（可能從北大阪急行開來）的車逐班抓列車頁，才有 箕面萱野〜江坂 的時刻。
3. 其餘的車每種（線、最後一個發車站、行先）只抽查幾班，用來推算終點的到達時刻。
4. 新電車的活動日臨時班表抓 EVENT_DATES 那兩天（--events，過了那天就抓不到）→ raw_event.json。
阪急、近鉄的直通區間不抓，由 convert_timetable.py 從本專案的 Hankyu、Kintetsu 取得。

單線程、每秒最多兩次；一遇到 403/429 就停（進度已存檔，三天內重跑會接續）。
用法：py data/Japan/Osaka_Metro/script/timetable.py [--lines 23100,22700] [--events]
      --lines：只重抓這些線，其餘沿用現有的 raw_timetable.json
"""
import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402

ekitan.INTERVAL = 0.5
ekitan.COOLDOWNS = ()        # 被擋就停，不自動重試

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
LINES = {"22200": "御堂筋線", "22600": "谷町線", "22400": "四つ橋線", "22700": "中央線", "22500": "千日前線",
         "22300": "堺筋線", "22800": "長堀鶴見緑地線", "56100": "今里筋線", "23100": "南港ポートタウン線"}
KITAKYU = {"箕面萱野", "箕面船場阪大前", "千里中央", "桃山台", "緑地公園"}
SAMPLES = 3
# 沒有活動的平日與休日。重抓前先看 https://subway.osakametro.co.jp/guide/relief_service/index.php ，避開列出的日子
DATES = {"weekday": date(2027, 1, 5), "holiday": date(2027, 2, 20)}
NEW_TRAM = {"23100": "南港ポートタウン線"}
EVENT_DATES = {"weekday": date(2026, 12, 28), "holiday": date(2026, 12, 27)}      # 官網 PDF 的 A1、M1


def scan(pages, lines, dates):
    trains = ekitan.collect_lines(pages, lines, ekitan.topo_names(JSON_DIR), dates)
    if ekitan.FAILS or not all(trains.values()):
        sys.exit(f"❌ 站頁抓取失敗，不寫檔；重跑會接續：{ekitan.FAILS[:3]}")
    return trains


def record(key, t):
    return {"line": t["line"], "tx": key.split("|")[1], "dest": t["dest"], "deps": t["deps"]}


def dump(name, out):
    (RAW_DIR / name).write_text(
        "{" + ",\n".join(f'"{d}":[\n' + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rs) + "]"
                         for d, rs in out.items()) + "}", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", default=",".join(LINES))
    ap.add_argument("--events", action="store_true")
    args = ap.parse_args()
    lines = {lid: LINES[lid] for lid in args.lines.split(",")}
    pages = ekitan.PageCache(RAW_DIR / "raw_timetable.json.partial.jsonl")
    trains = scan(pages, lines, DATES)
    events = scan(pages, NEW_TRAM, EVENT_DATES) if args.events else None

    jobs, sampled = [], Counter()
    for day, ts in trains.items():
        for key, t in ts.items():
            whole = t["line"] == "御堂筋線" and (t["dest"] in KITAKYU or t["deps"][0][1] == "江坂")
            kind = (t["line"], t["deps"][-1][1], t["dest"])
            if not whole:
                sampled[kind] += 1
            if whole or sampled[kind] <= SAMPLES:
                jobs.append((day, key))
    print(f"🚆 平日 {len(trains['weekday'])}／休日 {len(trains['holiday'])} 班，要查列車頁 {len(jobs)} 班 "
          f"{dict(Counter(trains[d][k]['line'] for d, k in jobs))}", flush=True)

    detail = {}
    for i, (day, key) in enumerate(jobs, 1):
        def load():
            html = ekitan.get(ekitan.BASE + trains[day][key]["url"])
            return ekitan.parse_train(html) if html else None
        page = pages.fetch(f"{day}|{key}", load)
        if not page or len(page["stops"]) < 2:
            sys.exit(f"❌ 列車頁無法解析 {trains[day][key]['url']}，不寫檔；重跑會接續")
        detail[day, key] = page
        if i % 100 == 0:
            print(f"  {i}/{len(jobs)}", flush=True)

    keep = json.loads((RAW_DIR / "raw_timetable.json").read_text(encoding="utf-8")) if len(lines) < len(LINES) else {}
    out = {}
    for day, ts in trains.items():
        out[day] = [r for r in keep.get(day, []) if r["line"] not in lines.values()]
        for key, t in ts.items():
            r = record(key, t)
            if (day, key) in detail:
                r["stops"] = detail[day, key]["stops"]
            out[day].append(r)
    dump("raw_timetable.json", out)
    if events:
        dump("raw_event.json", {day: [record(k, t) for k, t in ts.items()] for day, ts in events.items()})
    pages.done()
    print(f"✅ 平日 {len(out['weekday'])}／休日 {len(out['holiday'])} 班，列車頁 {len(detail)}")


if __name__ == "__main__":
    main()
