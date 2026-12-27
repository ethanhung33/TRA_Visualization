#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 西日本鉄道 時刻表爬蟲（駅探 ekitan.com → raw/raw_timetable.json）

1. 每條線每站一頁 × 平日/休日，以 tx 串出每班車的發車時刻（ekitan.collect_lines）。
2. 逐班抓列車頁（待避站的到達時刻）。跨線的車在各線各有一個 tx，番号相同且已抓到的整班車涵蓋所有發車時刻 → 沿用，不重抓。
   平日與休日各站發車時刻完全相同的車也只抓一次。
3. 只在貝塚線、太宰府線內跑的車每種（最後一個發車站、行先）只抽查幾班取得終點前的行駛分鐘。

單線程、每秒最多兩次；一遇到 403/429 就停（進度已存檔，三天內重跑會接續）。
用法：py data/Japan/Nishitetsu/script/timetable.py [--stations-only]
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402

ekitan.INTERVAL = 0.5
ekitan.COOLDOWNS = ()        # 被擋就停，不自動重試

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
LINES = {"30800": "天神大牟田線", "30900": "太宰府線", "31000": "甘木線", "31100": "貝塚線"}
SIMPLE = {"貝塚線", "太宰府線"}
SAMPLES = 3


def tail(key):
    return key.split("-")[-1]


def covers(page, deps):
    have = {(s["sta"], s["dep"] % 1440) for s in ekitan.to_stops(page["stops"])}
    return all((n, d % 1440) in have for d, n, _ in deps)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stations-only", action="store_true")
    args = ap.parse_args()
    pages = ekitan.PageCache(RAW_DIR / "raw_timetable.json.partial.jsonl")
    trains = ekitan.collect_lines(pages, LINES, ekitan.topo_names(JSON_DIR))

    # (日, 番号) → 整班車在各線的所有發車時刻。貝塚線自己編號，會與天神大牟田線撞號，分開算
    whole = defaultdict(set)
    for day, ts in trains.items():
        for key, t in ts.items():
            whole[day, t["line"] == "貝塚線", tail(key)] |= {(n, d % 1440) for d, n, _ in t["deps"]}

    jobs, sampled = [], Counter()
    for day, ts in trains.items():
        through = {tail(k) for k, t in ts.items() if t["line"] == "天神大牟田線"}
        for key, t in ts.items():
            if t["line"] == "貝塚線" or (t["line"] in SIMPLE and tail(key) not in through):
                kind = (t["line"], t["deps"][-1][1], t["dest"])
                sampled[kind] += 1
                if sampled[kind] > SAMPLES:
                    continue
            jobs.append((day, key))
    print(f"🚆 要查 {len(jobs)} 筆（{dict(Counter(trains[d][k]['line'] for d, k in jobs))}），"
          f"番号不重複 {len({(d, tail(k)) for d, k in jobs})} 班", flush=True)
    if args.stations_only:
        return

    detail, got, fetched = {day: {} for day in trains}, defaultdict(list), 0
    for i, (day, key) in enumerate(jobs, 1):
        t = trains[day][key]
        me = (t["line"] == "貝塚線", tail(key))
        same = [day] + [d for d in trains if d != day and whole[(d, *me)] == whole[(day, *me)]]
        page = next((p for d in same for p in got[(d, *me)] if covers(p, t["deps"])), None)
        if page is None:
            def load():
                html = ekitan.get(ekitan.BASE + t["url"])
                return ekitan.parse_train(html) if html else None
            page = pages.fetch(f"{day}|{key}", load)
            fetched += 1
            if not page or len(page["stops"]) < 2:
                continue
            got[(day, *me)].append(page)
        detail[day][key] = page
        if i % 200 == 0:
            print(f"  {i}/{len(jobs)}｜抓 {fetched}｜失敗 {len(ekitan.FAILS)}", flush=True)
    if len(ekitan.FAILS) > 0.01 * fetched:
        sys.exit(f"❌ 失敗 {len(ekitan.FAILS)} 頁，不寫檔；重跑只會補抓失敗的：{ekitan.FAILS[:3]}")

    out = {}
    for day, ts in trains.items():
        out[day] = []
        for key, t in ts.items():
            r = {"line": t["line"], "tx": key.split("|")[1], "dest": t["dest"], "deps": t["deps"]}
            if key in detail[day]:
                r["stops"], r["type"], r["opday"] = (detail[day][key][k] for k in ("stops", "type", "opday"))
            out[day].append(r)
    (RAW_DIR / "raw_timetable.json").write_text(
        "{" + ",\n".join(f'"{d}":[\n' + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rs) + "]"
                         for d, rs in out.items()) + "}", encoding="utf-8")
    pages.done()
    print(f"✅ 平日 {len(out['weekday'])}／休日 {len(out['holiday'])} 筆｜抓 {fetched} 頁｜失敗 {len(ekitan.FAILS)}")


if __name__ == "__main__":
    main()
