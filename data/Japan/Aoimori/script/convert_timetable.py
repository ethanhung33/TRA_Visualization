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

JSON_DIR = Path(__file__).parent.parent / "json"
NEIGHBORS = [
    ("JR東日本", "data/Japan/JR_East/", {"ominato_line", "hachinohe_line", "ou_main_line_2", "tsugaru_line"}),
]
IGR = {"盛岡", "青山", "厨川", "巣子", "滝沢", "渋民", "好摩", "岩手川口", "いわて沼宮内", "御堂", "奥中山高原", "小繋", "小鳥谷",
       "一戸", "二戸", "斗米", "金田一温泉"}      # 尚未收錄的 IGRいわて銀河鉄道（目時 以南直通）
RAPIDS = {"しもきた", "ふるさと大湊"}      # 駅探只寫愛稱；JR 官方時刻表的種別是快速，不是特急


def label(t):
    return f"快速{t['type']}" if t["type"] in RAPIDS else t["type"] or "普通"


if __name__ == "__main__":
    ops = ekitan.neighbor_stations(JSON_DIR, NEIGHBORS)
    ops["IGRいわて銀河鉄道"] = IGR
    ekitan.configure(other_operators=ops, other_paths={n: p for n, p, *_ in NEIGHBORS}, label_fn=label)
    ekitan.convert_system(JSON_DIR, link=True)
