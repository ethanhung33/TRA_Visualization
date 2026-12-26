#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""維基「東京モノレール羽田空港線」駅一覧 → topology.json（tools/wiki_topology.py）"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Tokyo_Monorail", "MO",
                        [("haneda", "東京モノレール羽田空港線", "東京モノレール羽田空港線")])
