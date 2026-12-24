#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 駅探 → raw_timetable.json、raw_dates.json（JR 四國）

LINES 的 lineId 由駅探四國地區頁（area/8）以路線名查出，不寫死。
用法：py data/Japan/JR_Shikoku/script/timetable.py [--dates-only]
"""
import re
import sys
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
WANT = ("予讃線", "内子線", "土讃線", "高徳線", "鳴門線", "徳島線", "牟岐線", "予土線", "本四備讃線", "瀬戸大橋線")


def find_lines():
    html = ekitan.get(f"{ekitan.BASE}/timetable/railway/area/8")
    if not html:
        sys.exit("❌ 路線清單抓取失敗")
    out = {}
    for a in BeautifulSoup(html, "html.parser").select("a[href*='/timetable/railway/line/']"):
        name = a.get_text(strip=True)
        if any(w in name for w in WANT):
            out[re.search(r"/line/(\d+)", a["href"])[1]] = name
    return out


if __name__ == "__main__":
    lines = find_lines()
    print(lines)
    if len(lines) < 8:
        sys.exit("❌ 路線數不足，請核對清單頁")
    ekitan.scrape(JSON_DIR, lines, dates_name="raw_dates.json")
