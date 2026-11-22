#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""維基駅一覧 → topology.json（tools/wiki_topology.py）"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
LINES = [
    [
        "ishikawa_line",
        "石川線",
        "北陸鉄道石川線"
    ],
    [
        "asanogawa_line",
        "浅野川線",
        "北陸鉄道浅野川線"
    ]
]

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Hokutetsu", "HKT", LINES)
