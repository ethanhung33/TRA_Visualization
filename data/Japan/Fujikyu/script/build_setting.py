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
# 富士回遊 與 JR 東日本同色
JR = json.loads((JSON_DIR.parents[1] / "JR_East/json/setting.json").read_text(encoding="utf-8"))["train_color"]["特急"]
COLORS = {          # 分組 → {車種: [深色模式, 淺色模式]}
    "普通": {"普通": ["#B0B0B0", "#969696"]},
    "特急": {"特急富士回遊": JR["特急富士回遊"], "フジサン特急": ["#FFCA5F", "#B36B00"],
           "富士山ビュー特急": ["#FF7B7B", "#C62828"]},
}
SETTING = {
    "system_id": "Fujikyu", "system_name": "富士急行",
    "data_fetch_strategy": "WEEKEND_FILE", "calendar_type": "WEEKDAY_BITMAP",
    "time_stretch_ratio": 0.35, "show_train_id": True, "timezone_offset": 9,
    "holiday_calendar": "data/Japan/holidays.json",
    "view_presets": {
        "main": {"name": "富士急行線 (大月-河口湖)", "lines": ["fujikyu_line"], "view_type": "LINEAR",
                 "button_color": ["#8C9EFF", "#283593"]},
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
