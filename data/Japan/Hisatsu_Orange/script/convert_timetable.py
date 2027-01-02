#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
raw_timetable.json＋raw_dates.json → timetable_weekday/holiday.json（tools/ekitan.py）

直通他社的區間（is_other）依相鄰系統 topology.json 的站名歸屬。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402
import tourist_trains   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
NEIGHBORS = [
    ("JR九州", "data/Japan/JR_Kyushu/", {"kagoshima_main_n", "kagoshima_main_s", "hisatsu", "ibusuki"}),
]

if __name__ == "__main__":
    ops = ekitan.neighbor_stations(JSON_DIR, NEIGHBORS)
    ekitan.configure(other_operators=ops, other_paths={n: p for n, p, *_ in NEIGHBORS})
    ekitan.convert_system(JSON_DIR, link=True)
    tourist_trains.apply(JSON_DIR.parent)
