#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""駅探 → raw_timetable.json（tools/ekitan.py）。用法：py data/Japan/Toyama_Chitetsu/script/timetable.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
LINES = {"46900": "本線", "47100": "立山線", "47000": "上滝線"}

if __name__ == "__main__":
    ekitan.scrape(JSON_DIR, LINES, dates_name="raw_dates.json")
