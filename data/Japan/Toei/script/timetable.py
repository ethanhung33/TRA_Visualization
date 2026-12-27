#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 公共交通オープンデータセンター（ODPT）公開 API → 都営交通 6 線的原始資料

不需要金鑰。授權 CC BY 4.0（東京都交通局・公共交通オープンデータ協議会），使用時要註明出處。
API 一次最多回 1000 筆，所以依「路線 × 運行日曆 × 方向」分開查；回滿 1000 筆就視為被截斷而中止。
輸出：raw/raw_timetable.json（列車）、raw/raw_railway.json（路線・車站・種別）
"""
import json
import sys
import time
from collections import Counter
from pathlib import Path

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
RAW_DIR.mkdir(exist_ok=True)
API = "https://api-public.odpt.org/api/v4/"
OP = {"odpt:operator": "odpt.Operator:Toei"}
LIMIT = 1000


def get(kind, **params):
    r = requests.get(API + kind, params={**OP, **params}, timeout=60)
    r.raise_for_status()
    time.sleep(1)
    return r.json()


def main():
    railways, stations, types = get("odpt:Railway"), get("odpt:Station"), get("odpt:TrainType")
    trains = []
    for rw in railways:
        rid = rw["owl:sameAs"]
        rows = []
        for direction in (rw["odpt:ascendingRailDirection"], rw["odpt:descendingRailDirection"]):
            for cal in ("Weekday", "SaturdayHoliday", "Saturday", "Holiday"):
                part = get("odpt:TrainTimetable", **{"odpt:railway": rid, "odpt:railDirection": direction,
                                                    "odpt:calendar": f"odpt.Calendar:{cal}"})
                if len(part) >= LIMIT:
                    sys.exit(f"❌ {rid} {direction} {cal}：回滿 {LIMIT} 筆，可能被截斷")
                rows += part
        total = len(get("odpt:TrainTimetable", **{"odpt:railway": rid}))
        got = Counter(t["odpt:calendar"].split(":")[1] for t in rows)
        print(rw["dc:title"], len(rows), dict(got), f"不分日曆查得 {total}", {t.get("dc:date", "")[:10] for t in rows}, flush=True)
        if total < LIMIT and total != len(rows):
            print("   ⚠️ 筆數不合，可能有其他運行日曆")
        trains += rows
    (RAW_DIR / "raw_railway.json").write_text(json.dumps(
        {"railways": railways, "stations": stations, "types": types}, ensure_ascii=False, indent=1), encoding="utf-8")
    (RAW_DIR / "raw_timetable.json").write_text(json.dumps(trains, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"完成：{len(trains)} 筆")


if __name__ == "__main__":
    main()
