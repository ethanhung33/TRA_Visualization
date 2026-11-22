#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_setting.py — 依拓樸與已轉換的時刻表產生 setting.json

- view_presets：PRESETS 手寫；time_stretch_ratio 依視圖總長 clamp(km/120, 0.35, 1.0)（同 JR_East）
- train_color：蒐集時刻表實際出現的種別，通用種別套日本線統一色票，特急依 NAMED，其餘自動配色

用法：py data/Japan/JR_Central/script/build_setting.py
"""
import sys
import json
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"

# (key, 名稱, view_type, lines, button_color)
PRESETS = [
    ("tokaido", "東海道本線 (熱海-米原)", "LINEAR",
     ["tokaido_main_line_s", "tokaido_main_line"], ["#FF9800", "#E65100"]),
    ("chuo", "中央本線 (名古屋-塩尻)", "LINEAR",
     ["chuo_main_line", "chuo_main_line_n"], ["#4CAF50", "#2E7D32"]),
    ("kansai_kisei", "関西本線・紀勢本線 (名古屋-亀山-新宮)", "LINEAR",
     ["kansai_main_line", "kisei_main_line"], ["#00BCD4", "#00838F"]),
    ("ise", "伊勢方面 (名古屋-多気-鳥羽)", "LINEAR",
     ["kansai_main_line", {"id": "kisei_main_line", "start": "亀山", "end": "多気"},
      "sangu_line"], ["#03A9F4", "#0277BD"]),
    ("takayama", "高山本線 (岐阜-猪谷)", "LINEAR",
     ["takayama_main_line"], ["#E91E63", "#AD1457"]),
    ("iida", "飯田線 (豊橋-辰野)", "LINEAR", ["iida_line"], ["#3F51B5", "#283593"]),
    ("minobu", "身延線 (富士-甲府)", "LINEAR", ["minobu_line"], ["#9C27B0", "#6A1B9A"]),
    ("gotemba", "御殿場線 (国府津-沼津)", "LINEAR", ["gotemba_line"], ["#8BC34A", "#558B2F"]),
    ("taita", "太多線 (多治見-美濃太田)", "LINEAR", ["taita_line"], ["#FFC107", "#FF8F00"]),
    ("taketoyo", "武豊線 (大府-武豊)", "LINEAR", ["taketoyo_line"], ["#009688", "#00695C"]),
    ("meisho", "名松線 (松阪-伊勢奥津)", "LINEAR", ["meisho_line"], ["#795548", "#4E342E"]),
    ("mino_akasaka", "美濃赤坂支線 (大垣-美濃赤坂)", "LINEAR",
     ["tokaido_mino_akasaka"], ["#FF5722", "#BF360C"]),
]

GENERIC = {
    "普通": ["#B0B0B0", "#969696"],
    "快速": ["#5BD1C4", "#00796B"],
    "区間快速": ["#8FC9FF", "#1565C0"],
    "新快速": ["#FF9472", "#D84315"],
    "特別快速": ["#FFCA5F", "#EF6C00"],
    "ホームライナー": ["#B98EFF", "#6A1B9A"],
    "快速みえ": ["#4DD0E1", "#00838F"],
    "急行": ["#FF9472", "#D84315"],
}
NAMED = {
    "特急しなの": ["#AED6F1", "#1A5276"],
    "特急ひだ": ["#FF7B7B", "#C62828"],
    "特急南紀": ["#FFAB40", "#E65100"],
    "特急ふじかわ": ["#CE93D8", "#6A1B9A"],
    "特急伊那路": ["#90CAF9", "#1565C0"],
    "特急湘南": ["#FFAB91", "#BF360C"],
    "特急ふじさん": ["#81C784", "#1B5E20"],
    "特急しらさぎ": ["#80DEEA", "#00838F"],
    "寝台特急サンライズ出雲": ["#AED6F1", "#1A5276"],
    "寝台特急サンライズ瀬戸": ["#AED6F1", "#1A5276"],
    "快速みすず": ["#F5B7B1", "#943126"],
    "特急踊り子": ["#FF8A80", "#C62828"],
}
FALLBACK = [["#F5B7B1", "#943126"], ["#A9DFBF", "#196F3D"], ["#F9E79F", "#9A7D0A"],
            ["#D7BDE2", "#5B2C6F"], ["#F5CBA7", "#A04000"], ["#A3E4D7", "#0E6251"],
            ["#AED6F1", "#1A5276"], ["#FADBD8", "#922B21"]]


def span_km(lines, seg_by_id):
    total = 0.0
    for l in lines:
        sid = l if isinstance(l, str) else l["id"]
        sts = seg_by_id[sid]["stations"]
        names = [x["name"] for x in sts]
        i, j = 0, len(sts) - 1
        if isinstance(l, dict):
            i, j = names.index(l["start"]), names.index(l["end"])
        total += abs(sts[j]["km"] - sts[i]["km"])
    return total


def main():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    seg_by_id = {s["id"]: s for s in topo["segments"]}
    types = set()
    for fn in ("timetable_weekday.json", "timetable_holiday.json"):
        p = JSON_DIR / "timetable" / fn
        if p.exists():
            types |= {t["type"] for t in json.load(open(p, encoding="utf-8"))}

    presets = {}
    for key, name, vt, lines, btn in PRESETS:
        km = span_km(lines, seg_by_id)
        presets[key] = {"name": name, "lines": lines, "view_type": vt, "button_color": btn,
                        "time_stretch_ratio": round(min(1.0, max(0.35, km / 120)), 2)}

    color = {"普通": {}, "快速": {}, "特急": {}}
    fb = 0
    for t in sorted(types):
        if t in GENERIC:
            grp = "普通" if t == "普通" else ("特急" if t == "ホームライナー" else "快速")
            color[grp][t] = GENERIC[t]
        elif t in NAMED:
            color["快速" if t.startswith("快速") else "特急"][t] = NAMED[t]
        else:
            grp = "特急" if t.startswith("特急") else "快速"
            color[grp][t] = FALLBACK[fb % len(FALLBACK)]
            fb += 1
            print(f"  自動配色：{t}")
    color = {k: v for k, v in color.items() if v}

    setting = {
        "system_id": "JR_Central",
        "system_name": "東海旅客鉄道",
        "data_fetch_strategy": "WEEKEND_FILE",
        "calendar_type": "WEEKDAY_BITMAP",
        "time_stretch_ratio": 0.6,
        "show_train_id": True,
        "timezone_offset": 9,
        "holiday_calendar": "data/Japan/holidays.json",
        "view_presets": presets,
        "train_color": color,
    }
    with open(JSON_DIR / "setting.json", "w", encoding="utf-8") as f:
        json.dump(setting, f, ensure_ascii=False, indent=2)
    print(f"✅ setting.json：{len(presets)} 個 preset、{sum(len(v) for v in color.values())} 種別")


if __name__ == "__main__":
    main()
