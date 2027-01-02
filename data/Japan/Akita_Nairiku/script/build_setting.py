#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""產生 setting.json（車種固定，出現沒有配色的車種時會中止）"""
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).resolve().parent.parent / "json"
COLORS = {          # 分組 → {車種: [深色模式, 淺色模式]}
    "普通": {"普通": ["#B0B0B0", "#969696"], "快速": ["#5BD1C4", "#00796B"]},
    "急行": {"急行もりよし": ["#FF9472", "#D84315"]},
    "観光列車": {"急行もりよし 秋田マタギ号": ["#FF7B7B", "#C62828"], "急行もりよし 笑EMI": ["#FF9FD0", "#C2185B"],
              "急行もりよし 秋田縄文号": ["#E0A878", "#8D4A1E"]},
}
SETTING = {
    "system_id": "Akita_Nairiku", "system_name": "秋田內陸縱貫鐵道",
    "data_fetch_strategy": "WEEKEND_FILE", "calendar_type": "WEEKDAY_BITMAP",
    "time_stretch_ratio": 0.35, "show_train_id": True, "timezone_offset": 9,
    "holiday_calendar": "data/Japan/holidays.json",
    "view_presets": {
        "main": {"name": "秋田內陸線 (鷹巢-角館)", "lines": ["nairiku_line"], "view_type": "LINEAR",
                 "button_color": ["#FF7B7B", "#C62828"]},
    },
    "train_color": COLORS,
}

if __name__ == "__main__":
    types = {t["type"] for k in ("weekday", "holiday")
             for t in json.loads((JSON_DIR / f"timetable/timetable_{k}.json").read_text(encoding="utf-8"))}
    missing = types - {t for g in COLORS.values() for t in g}
    if missing:
        sys.exit(f"❌ 沒有配色的車種：{missing}")
    (JSON_DIR / "setting.json").write_text(json.dumps(SETTING, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✅ setting.json", sorted(types))
