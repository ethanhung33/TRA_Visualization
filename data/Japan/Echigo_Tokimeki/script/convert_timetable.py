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
    ("愛之風富山鐵道", "data/Japan/Ainokaze/"),
    ("IR石川鐵道", "data/Japan/IR_Ishikawa/"),
    ("信濃鐵道", "data/Japan/Shinano_Railway/"),
    ("JR東日本", "data/Japan/JR_East/", {"shinetsu_main_line_3"}),
]
HOKUHOKU = {"くびき", "大池いこいの森", "うらがわら", "虫川大杉", "ほくほく大島", "まつだい", "十日町", "しんざ",
            "美佐島", "魚沼丘陵", "六日町", "越後湯沢"}      # 尚未收錄的ほくほく線（犀潟 以東直通）


if __name__ == "__main__":
    ops = ekitan.neighbor_stations(JSON_DIR, NEIGHBORS)
    ops["北越急行"] = HOKUHOKU
    ekitan.configure(other_operators=ops, other_paths={n: p for n, p, *_ in NEIGHBORS})
    ekitan.convert_system(JSON_DIR, link=True)
    tourist_trains.apply(JSON_DIR.parent)
