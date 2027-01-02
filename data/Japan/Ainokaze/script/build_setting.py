#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""依時刻表實際出現的種別產生 setting.json"""
import sys
import json

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
from pathlib import Path

JSON_DIR = Path(__file__).parent.parent / "json"
PALETTE = {
    "普通": ["#B0B0B0", "#969696"], "快速": ["#5BD1C4", "#00796B"],
    "特急": ["#FF7B7B", "#C62828"],
}
LINER = ["#B98EFF", "#6A1B9A"]
TOURIST = json.loads((Path(__file__).parent / "tourist_trains.json").read_text(encoding="utf-8"))["types"]
FALLBACK = [["#F5B7B1", "#943126"], ["#A9DFBF", "#196F3D"], ["#F9E79F", "#9A7D0A"], ["#D7BDE2", "#5B2C6F"]]

if __name__ == "__main__":
    types = set()
    for fn in ("timetable_weekday.json", "timetable_holiday.json"):
        types |= {t["type"] for t in json.load(open(JSON_DIR / "timetable" / fn, encoding="utf-8"))}
    color, fb = {"普通": {}, "快速": {}, "特急": {}}, 0
    for t in sorted(types):
        if t in PALETTE:
            color["普通" if t == "普通" else ("特急" if t == "特急" else "快速")][t] = PALETTE[t]
        elif t in TOURIST:
            color.setdefault("観光列車", {})[t] = TOURIST[t]
        elif "ライナー" in t:
            color["快速"][t] = LINER
        else:
            color["特急" if t.startswith("特急") else "快速"][t] = FALLBACK[fb % 4]
            fb += 1
    setting = {
        "system_id": "Ainokaze", "system_name": "愛之風富山鐵道",
        "data_fetch_strategy": "WEEKEND_FILE", "calendar_type": "WEEKDAY_BITMAP",
        "time_stretch_ratio": 0.6, "show_train_id": True, "timezone_offset": 9,
        "holiday_calendar": "data/Japan/holidays.json",
        "view_presets": {"main": {"name": "愛之風富山鐵道線 (倶利伽羅-市振)", "lines": ["ainokaze_line"], "view_type": "LINEAR",
                                  "button_color": ['#81C784', '#2E7D32']}},
        "train_color": {k: v for k, v in color.items() if v},
    }
    json.dump(setting, open(JSON_DIR / "setting.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("✅ setting.json", sorted(types))
