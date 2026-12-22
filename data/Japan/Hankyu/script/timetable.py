#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 阪急電鉄 時刻表爬蟲（駅探 ekitan.com → json/raw_timetable.json）

2026-12 起 navitime 連不上（一律 403），改用駅探。爬蟲本體在 tools/ekitan.py。

用法：py data/Japan/Hankyu/script/timetable.py [--workers 4]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

LINES = {
    "19500": "京都本線",
    "19800": "神戸本線",
    "20000": "宝塚本線",
    "19700": "今津線",
    "19400": "伊丹線",
    "19900": "千里線",
    "20200": "嵐山線",
    "19600": "甲陽線",
    "20100": "箕面線",
}

if __name__ == "__main__":
    ekitan.scrape(JSON_DIR, LINES)
