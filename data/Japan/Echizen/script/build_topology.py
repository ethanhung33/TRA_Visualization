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
        "katsuyama_eiheiji_line",
        "勝山永平寺線",
        "えちぜん鉄道勝山永平寺線"
    ],
    [
        "mikuni_awara_line",
        "三国芦原線",
        "えちぜん鉄道三国芦原線"
    ]
]

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Echizen", "ECZ", LINES,
                        skip={"仁愛グランド前"})   # 臨時駅（イベント時のみ）
