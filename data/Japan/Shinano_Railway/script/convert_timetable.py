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
    ("越後心動鐵道", "data/Japan/Echigo_Tokimeki/"),
    ("JR東日本", "data/Japan/JR_East/", {"shinonoi_line", "iiyama_line", "chuo_main_line_1", "oito_line_1", "koumi_line"}),
]
GENERIC = {"普通", "快速"}
LOCALS = {"みょうこうスキー号"}      # 官方種別是普通


def label(t):
    """駅探對有愛稱的車只寫愛稱，共用工具會當成特急；しなの鉄道沒有特急，JR 官方時刻表的種別是快速或普通。"""
    typ = t["type"] or "普通"
    return typ if typ in GENERIC else "普通" if typ in LOCALS else f"快速{typ}"


if __name__ == "__main__":
    ops = ekitan.neighbor_stations(JSON_DIR, NEIGHBORS)
    ekitan.configure(other_operators=ops, other_paths={n: p for n, p, *_ in NEIGHBORS}, label_fn=label)
    ekitan.convert_system(JSON_DIR, link=True)
    tourist_trains.apply(JSON_DIR.parent)
