#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 東急電鉄 時刻表爬蟲（駅探 ekitan.com → raw/raw_timetable.json）

1. 每條線每站一頁（一頁就含兩個方向）× 平日/休日。同一班車在各站的 tx 相同 → 串出整班車的發車時刻。
2. 直通東京メトロ的車已有整班車的到發時刻（Tokyo_Metro/raw/raw_through.json），以發車時刻配對，不再抓。
3. 其餘在 DETAIL 各線的車逐班抓列車頁（要有待避站的到達時刻與他社區間）。
4. 池上、多摩川、世田谷、こどもの国線沒有待避，只抽查幾班取得終點前一站的行駛分鐘。

單線程、每秒最多兩次；一遇到 403/429 就停（進度已存檔，三天內重跑會接續）。
用法：py data/Japan/Tokyu/script/timetable.py [--stations-only]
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
THROUGH = ROOT / "data/Japan/Tokyo_Metro/raw/raw_through.json"
LINES = {"13600": "東横線", "13200": "目黒線", "61000": "新横浜線", "13500": "田園都市線", "13300": "大井町線",
         "13000": "池上線", "13700": "多摩川線", "13400": "世田谷線", "13100": "こどもの国線"}
DETAIL = {"東横線", "目黒線", "新横浜線", "田園都市線", "大井町線"}
METRO_NAMES = {"溝の口〔東急線〕": "溝の口"}       # 東京メトロ官網的寫法 → 拓樸站名
SAMPLES = 3                  # 小線：每種（線、最後一個發車站、行先）抽查幾班


def match_through(day, trains):
    """站頁串出的車 ↔ raw_through 的整班車：所有發車站的時刻都相同才算。→ {key: (Metro 的車次 id, 整班車的停靠站)}"""
    index = defaultdict(set)
    full = {k: [[METRO_NAMES.get(n, n), a, d] for n, a, d in v]
            for k, v in json.loads(THROUGH.read_text(encoding="utf-8")).items() if k.startswith(day + "|")}
    deps = {}
    for k, stops in full.items():
        deps[k] = {n: d % 1440 for n, a, d in stops if d is not None}
        for n, d in deps[k].items():
            index[n, d].add(k)
    out, vague = {}, 0
    for key, t in trains.items():
        cand = set.intersection(*(index.get((n, d % 1440), set()) for d, n, _ in t["deps"]))
        same = {json.dumps(full[k]) for k in cand}
        if len(same) == 1:
            out[key] = min(cand).split("|")[1], full[min(cand)]
        vague += len(same) > 1
    print(f"  {day}：{len(trains)} 筆，{len(out)} 筆已有直通資料（配到多班 {vague}）")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stations-only", action="store_true")
    args = ap.parse_args()
    pages = ekitan.PageCache(RAW_DIR / "raw_timetable.json.partial.jsonl")
    trains = ekitan.collect_lines(pages, LINES, ekitan.topo_names(JSON_DIR))
    known = {day: match_through(day, ts) for day, ts in trains.items()}

    # 要抓的列車頁
    jobs, sampled = [], Counter()
    for day, ts in trains.items():
        for key, t in ts.items():
            if key in known[day]:
                continue
            if t["line"] not in DETAIL:
                kind = (t["line"], t["deps"][-1][1], t["dest"])
                sampled[kind] += 1
                if sampled[kind] > SAMPLES:
                    continue
            jobs.append((day, key))
    print(f"🚆 要逐班抓 {len(jobs)} 頁（{dict(Counter(trains[d][k]['line'] for d, k in jobs))}）", flush=True)
    if args.stations_only:
        return
    detail = {day: {} for day in trains}
    for i, (day, key) in enumerate(jobs, 1):
        def load():
            html = ekitan.get(ekitan.BASE + trains[day][key]["url"])
            return ekitan.parse_train(html) if html else None
        t = pages.fetch(f"{day}|{key}", load)
        if t and len(t["stops"]) >= 2:
            detail[day][key] = t
        if i % 200 == 0:
            print(f"  {i}/{len(jobs)}｜失敗 {len(ekitan.FAILS)}", flush=True)
    if len(ekitan.FAILS) > 0.01 * len(jobs):
        sys.exit(f"❌ 失敗 {len(ekitan.FAILS)} 頁，不寫檔；重跑只會補抓失敗的：{ekitan.FAILS[:3]}")

    out = {}
    for day, ts in trains.items():
        out[day] = []
        for key, t in ts.items():
            r = {"line": t["line"], "tx": key.split("|")[1], "dest": t["dest"], "deps": t["deps"]}
            if key in known[day]:
                r["op"], r["stops"] = known[day][key]
            elif key in detail[day]:
                r["stops"], r["type"], r["opday"] = (detail[day][key][k] for k in ("stops", "type", "opday"))
            out[day].append(r)
    (RAW_DIR / "raw_timetable.json").write_text(
        "{" + ",\n".join(f'"{d}":[\n' + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rs) + "]"
                         for d, rs in out.items()) + "}", encoding="utf-8")
    pages.done()
    print(f"✅ 平日 {len(out['weekday'])}／休日 {len(out['holiday'])} 筆｜失敗 {len(ekitan.FAILS)}")


if __name__ == "__main__":
    main()
