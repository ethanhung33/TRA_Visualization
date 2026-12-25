#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
arrivals.py — 抽查列車，取得「最後發車站 → 終點/邊界站」的行駛分鐘 → json/raw_arrivals.json

各站時刻表沒有到達時刻。對每種（前一站, 終點, 種別）依時刻均勻抽 SAMPLES 班，查該班車的停靠頁，
取行駛分鐘的中位數。已查過的組合不重查。單線程、每次間隔 2 秒。
"""
import json
import statistics
import sys
import time
from collections import defaultdict

import requests

from convert_timetable import Data, JSON_DIR, clean

API = "https://transfer.tokyometro.jp/api/stop"
OUT = JSON_DIR / "raw_arrivals.json"
SAMPLES = 3
DATES = {"weekday": "2027-01-04", "holiday": "2027-01-10"}


def iso(schedule, minute):
    day = DATES[schedule]
    if minute >= 1440:
        day, minute = f"{day[:8]}{int(day[8:]) + 1:02d}", minute - 1440
    return f"{day}T{minute // 60:02d}:{minute % 60:02d}:00+09:00"


def main():
    data = Data()
    need = defaultdict(list)
    for sch, frags in data.fragments().items():
        for tr in data.join(frags)[0]:
            t, name, code, kind, _, _ = tr["stops"][-1]
            end = data.end_station(tr)
            if end and end != name:
                need[f"{name}|{end}|{kind}"].append((t, sch, code, tr["last_id"]))
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    picks = {}
    for key, L in need.items():
        if key not in done:
            L.sort()
            picks[key] = [L[int(len(L) * (2 * i + 1) / (2 * SAMPLES))] for i in range(SAMPLES)] if len(L) > SAMPLES else L
    print(f"{len(need)} 種組合，要查 {len(picks)} 種、{sum(map(len, picks.values()))} 次", flush=True)
    if "--count" in sys.argv:
        for k in sorted(picks):
            print("  ", k, len(need[k]))
        return
    s = requests.Session()
    for key, L in picks.items():
        name, end, _ = key.split("|")
        vals = []
        for t, sch, code, op in L:
            time.sleep(2)
            r = s.get(API, params={"numbering": code, "operation": op, "datetime": iso(sch, t), "lang": "ja"}, timeout=30)
            if r.status_code in (403, 429):
                sys.exit(f"被拒絕（{r.status_code}），停止")
            if not r.ok:
                print("  ", key, op, r.status_code)
                continue
            stops = r.json().get("stops", [])
            dep = next((x["departure_time"] for x in stops if clean(x["name"]) == name and "departure_time" in x), None)
            arr = next((x.get("arrival_time") for x in stops if clean(x["name"]) == end), None)
            if dep and arr:
                m = [int(v[8:10]) * 1440 + int(v[11:13]) * 60 + int(v[14:16]) for v in (dep, arr)]
                vals.append(m[1] - m[0])
            else:
                print("  ", key, op, "找不到", [clean(x["name"]) for x in stops][-3:])
        if vals:
            done[key] = int(statistics.median_low(vals))
            OUT.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
        print(key, vals, flush=True)


if __name__ == "__main__":
    main()
