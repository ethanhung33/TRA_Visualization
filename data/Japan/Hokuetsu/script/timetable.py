#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""駅探 → raw_timetable.json、raw_dates.json（tools/ekitan.py）。用法：py data/Japan/Hokuetsu/script/timetable.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
LINES = {"42600": "ほくほく線"}

if __name__ == "__main__":
    ekitan.scrape(JSON_DIR, LINES, dates_name="raw_dates.json")
