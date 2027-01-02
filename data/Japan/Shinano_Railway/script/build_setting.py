#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""依時刻表實際出現的種別產生 setting.json"""
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
PRESETS = {
    "shinano": {"name": "信濃鐵道線 (軽井沢-篠ノ井-長野)", "lines": ["shinano_line", "shinetsu_line"], "view_type": "LINEAR",
             "button_color": ["#FF6F61", "#B3261E"]},
    "kita": {"name": "北信濃線 (長野-妙高高原)", "lines": ["kita_shinano_line"], "view_type": "LINEAR",
             "button_color": ["#64B5F6", "#1565C0"]},
}
PALETTE = {          # 分組 → {種別: [深色模式, 淺色模式]}
    "普通": {"普通": ["#B0B0B0", "#969696"]},
    "快速": {"快速": ["#5BD1C4", "#00796B"], "快速軽井沢リゾート": ["#FFCA5F", "#EF6C00"],
             "快速しなのサンライズ号": ["#FF9472", "#D84315"], "快速しなのサンセット": ["#B98EFF", "#6A1B9A"],
             "快速みょうこうＲａｐｉｄ号": ["#8FC9FF", "#1565C0"], "快速みょうこうスキーリレー号": ["#86D98A", "#2E7D32"]},
}
PALETTE["観光列車"] = json.loads((Path(__file__).parent / "tourist_trains.json").read_text(encoding="utf-8"))["types"]
FALLBACK = [["#F5B7B1", "#943126"], ["#A9DFBF", "#196F3D"], ["#F9E79F", "#9A7D0A"], ["#D7BDE2", "#5B2C6F"]]

if __name__ == "__main__":
    types = set()
    for fn in ("timetable_weekday.json", "timetable_holiday.json"):
        types |= {t["type"] for t in json.loads((JSON_DIR / "timetable" / fn).read_text(encoding="utf-8"))}
    color = {g: {t: c for t, c in ts.items() if t in types} for g, ts in PALETTE.items()}
    rest = sorted(types - {t for ts in PALETTE.values() for t in ts})
    for i, t in enumerate(rest):
        color.setdefault("特急" if t.startswith("特急") else "其他", {})[t] = FALLBACK[i % len(FALLBACK)]
    setting = {
        "system_id": "Shinano_Railway", "system_name": "信濃鐵道",
        "data_fetch_strategy": "WEEKEND_FILE", "calendar_type": "WEEKDAY_BITMAP",
        "time_stretch_ratio": 0.7, "show_train_id": True, "timezone_offset": 9,
        "holiday_calendar": "data/Japan/holidays.json",
        "view_presets": PRESETS,
        "train_color": {g: ts for g, ts in color.items() if ts},
    }
    (JSON_DIR / "setting.json").write_text(json.dumps(setting, ensure_ascii=False, indent=2), encoding="utf-8")
    print("✅ setting.json", sorted(types), "｜自動配色：", rest)
