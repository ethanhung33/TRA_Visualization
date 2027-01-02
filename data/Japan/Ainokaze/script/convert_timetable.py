#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
raw_timetable.json → timetable_weekday/holiday.json（tools/ekitan.py）

直通他社區間的 is_other 歸屬：直接讀相鄰系統的 topology.json 取站名（先列者優先），
不必手寫站名清單；JR西日本 只取七尾線（全拓樸太大，同名站會誤歸）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402
import tourist_trains   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
ROOT = Path(__file__).resolve().parents[4]
NEIGHBORS = [
    ("福井幸福鐵道", "data/Japan/Hapi_Line/"),
    ("IR石川鐵道", "data/Japan/IR_Ishikawa/"),
    ("愛之風富山鐵道", "data/Japan/Ainokaze/"),
    ("越後心動鐵道", "data/Japan/Echigo_Tokimeki/"),
    ("JR西日本", "data/Japan/JR_West/"),
]
JR_WEST_SEGMENTS = {"nanao_line", "etsumi_kita_line", "obama_line", "hokuriku_main_line",
                    "johana_line", "himi_line"}      # JR西日本拓樸只取這些段


def other_operators():
    own = {st["name"] for s in json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))["segments"]
           for st in s["stations"]}
    ops, taken = {}, set(own)
    for name, path in NEIGHBORS:
        p = ROOT / path / "json" / "topology.json"
        if not p.exists():
            continue
        segs = json.load(open(p, encoding="utf-8"))["segments"]
        if name == "JR西日本":
            segs = [s for s in segs if s["id"] in JR_WEST_SEGMENTS]
        names = {st["name"] for s in segs for st in s["stations"]} - taken
        ops[name] = names
        taken |= names
    return ops


if __name__ == "__main__":
    ekitan.configure(other_operators=other_operators(), other_paths=dict(NEIGHBORS))
    ekitan.convert_system(JSON_DIR)
    tourist_trains.apply(JSON_DIR.parent)          # 手寫的觀光列車（script/tourist_trains.json）
