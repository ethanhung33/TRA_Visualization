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
        "honsen",
        "本線",
        "富山地方鉄道本線"
    ],
    [
        "tateyama_line",
        "立山線",
        "富山地方鉄道立山線"
    ],
    [
        "fujikoshi_line",
        "不二越線",
        "富山地方鉄道不二越線"
    ],
    [
        "kamidaki_line",
        "上滝線",
        "富山地方鉄道上滝線"
    ]
]

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Toyama_Chitetsu", "TCT", LINES)
