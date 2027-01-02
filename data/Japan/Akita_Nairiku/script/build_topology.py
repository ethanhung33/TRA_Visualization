#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""維基「秋田内陸縦貫鉄道秋田内陸線」駅一覧 → topology.json（tools/wiki_topology.py）"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Akita_Nairiku", "ANR", [("nairiku_line", "秋田内陸線", "秋田内陸縦貫鉄道秋田内陸線")])
