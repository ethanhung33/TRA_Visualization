#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""維基「大井川鐵道大井川本線」「大井川鐵道井川線」駅一覧 → topology.json（tools/wiki_topology.py）"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Oigawa", "OIR", [
        ("main_line", "大井川本線", "大井川鐵道大井川本線"),
        ("ikawa_line", "井川線", "大井川鐵道井川線"),
    ])
