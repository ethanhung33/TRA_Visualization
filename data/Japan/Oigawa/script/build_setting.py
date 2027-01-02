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
    "普通": {"普通": ["#B0B0B0", "#969696"], "直行": ["#FFCA5F", "#EF6C00"]},
    "観光列車": {"EL急行": ["#FF9472", "#D84315"], "きかんしゃトーマス": ["#6FB7FF", "#1565C0"],
              "きかんしゃパーシー": ["#86D98A", "#2E7D32"]},
    "井川線": {"トロッコ列車": ["#FF7B7B", "#C62828"], "星空列車": ["#B9A5FF", "#4527A0"]},
}
SETTING = {
    "system_id": "Oigawa", "system_name": "大井川鐵道",
    "data_fetch_strategy": "WEEKEND_FILE", "calendar_type": "WEEKDAY_BITMAP",
    "time_stretch_ratio": 0.25, "show_train_id": True, "timezone_offset": 9,
    "holiday_calendar": "data/Japan/holidays.json",
    "view_presets": {
        # 川根温泉笹間渡～千頭 自 2022 年起不通，留在拓樸與路網圖，視圖只畫有車的區間
        "main": {"name": "大井川本線 (金谷-川根温泉笹間渡)", "lines": [{"id": "main_line", "start": "金谷", "end": "川根温泉笹間渡"}],
                 "view_type": "LINEAR", "button_color": ["#FF9472", "#D84315"]},
        "ikawa": {"name": "井川線・南アルプスあぷとライン (千頭-井川)", "lines": ["ikawa_line"],
                  "view_type": "LINEAR", "button_color": ["#FF7B7B", "#C62828"]},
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
