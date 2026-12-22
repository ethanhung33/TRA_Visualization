#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 京福電気鉄道（嵐電） 時刻表爬蟲（駅探 ekitan.com → json/raw_timetable.json）

2026-12 起 navitime 連不上（一律 403），改用駅探。爬蟲本體在 tools/ekitan.py。

用法：py data/Japan/Keifuku/script/timetable.py [--workers 4]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

LINES = {
    "18000": "嵐山本線",
    "17900": "北野線",
}

if __name__ == "__main__":
    ekitan.scrape(JSON_DIR, LINES)
