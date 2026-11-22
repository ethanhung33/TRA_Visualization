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
        "fukubu_line",
        "福武線",
        "福井鉄道福武線"
    ],
    [
        "fukubu_ekimae",
        "福武線 福井駅支線",
        "福井鉄道福武線",
        [
            "福井"
        ]
    ]
]

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Fukui_Railway", "FKR", LINES)
