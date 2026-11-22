#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""依時刻表實際出現的種別產生 setting.json"""
import sys
import json
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
PALETTE = {
    "普通": ["#B0B0B0", "#969696"], "各駅停車": ["#B0B0B0", "#969696"],
    "快速": ["#5BD1C4", "#00796B"], "急行": ["#FF9472", "#D84315"],
    "快速急行": ["#FFCA5F", "#EF6C00"], "特急": ["#FF7B7B", "#C62828"],
}
GROUP = {"普通": "普通", "各駅停車": "普通", "特急": "特急"}
LINER = ["#B98EFF", "#6A1B9A"]
FALLBACK = [["#F5B7B1", "#943126"], ["#A9DFBF", "#196F3D"], ["#F9E79F", "#9A7D0A"], ["#D7BDE2", "#5B2C6F"]]
PRESETS = {
    "honsen": [
        "本線 (電鉄富山-宇奈月温泉)",
        [
            "honsen"
        ],
        [
            "#FF7043",
            "#BF360C"
        ]
    ],
    "tateyama": [
        "立山線 (電鉄富山-寺田-立山)",
        [
            {
                "id": "honsen",
                "start": "電鉄富山",
                "end": "寺田"
            },
            "tateyama_line"
        ],
        [
            "#66BB6A",
            "#1B5E20"
        ]
    ],
    "kamidaki": [
        "不二越・上滝線 (稲荷町-岩峅寺)",
        [
            "fujikoshi_line",
            "kamidaki_line"
        ],
        [
            "#AB47BC",
            "#6A1B9A"
        ]
    ]
}

if __name__ == "__main__":
    types = set()
    for fn in ("timetable_weekday.json", "timetable_holiday.json"):
        types |= {t["type"] for t in json.load(open(JSON_DIR / "timetable" / fn, encoding="utf-8"))}
    color, fb = {"普通": {}, "快速": {}, "特急": {}}, 0
    for t in sorted(types):
        if t in PALETTE:
            color[GROUP.get(t, "快速")][t] = PALETTE[t]
        elif "ライナー" in t:
            color["快速"][t] = LINER
        else:
            color["特急" if t.startswith("特急") else "快速"][t] = FALLBACK[fb % 4]
            fb += 1
    setting = {
        "system_id": "Toyama_Chitetsu", "system_name": "富山地方鐵道",
        "data_fetch_strategy": "WEEKEND_FILE", "calendar_type": "WEEKDAY_BITMAP",
        "time_stretch_ratio": 0.6, "show_train_id": True, "timezone_offset": 9,
        "holiday_calendar": "data/Japan/holidays.json",
        "view_presets": {k: {"name": n, "lines": l, "view_type": "LINEAR", "button_color": c}
                         for k, (n, l, c) in PRESETS.items()},
        "train_color": {k: v for k, v in color.items() if v},
    }
    json.dump(setting, open(JSON_DIR / "setting.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("✅ setting.json", sorted(types))
