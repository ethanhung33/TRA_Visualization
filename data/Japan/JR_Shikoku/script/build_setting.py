#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_setting.py — 依拓樸與已轉換的時刻表產生 setting.json

- view_presets：PRESETS 手寫；time_stretch_ratio 依視圖總長 clamp(km/120, 0.35, 1.0)（同 JR_East）
- train_color：蒐集時刻表實際出現的種別，通用種別套日本線統一色票，特急依 NAMED，其餘自動配色

用法：py data/Japan/JR_Shikoku/script/build_setting.py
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
    ("yosan", "予讃線 (高松-松山-宇和島)", "LINEAR", ["yosan"], ["#29B6F6", "#01579B"]),
    ("yosan_sea", "予讃線 海線 (松山-伊予長浜-伊予大洲)", "LINEAR",
     [{"id": "yosan", "start": "松山", "end": "向井原"}, "yosan_sea"], ["#4DD0E1", "#00838F"]),
    ("dosan", "土讃線 (多度津-高知-窪川)", "LINEAR", ["dosan"], ["#F44336", "#B71C1C"]),
    ("nanpu", "瀬戶大橋・土讃 (児島-宇多津-高知)", "LINEAR",
     ["seto_ohashi", {"id": "yosan", "start": "宇多津", "end": "多度津"},
      {"id": "dosan", "start": "多度津", "end": "高知"}], ["#EF5350", "#C62828"]),
    ("seto", "瀬戶大橋線 (児島-坂出-高松)", "LINEAR",
     ["seto_sakaide", {"id": "yosan", "start": "坂出", "end": "高松"}], ["#42A5F5", "#0D47A1"]),
    ("kotoku", "高徳線 (高松-徳島)", "LINEAR", ["kotoku"], ["#4CAF50", "#1B5E20"]),
    ("naruto", "鳴門線 (徳島-池谷-鳴門)", "LINEAR",
     [{"id": "kotoku", "start": "徳島", "end": "池谷"}, "naruto"], ["#AED581", "#558B2F"]),
    ("tokushima", "徳島線 (阿波池田-徳島)", "LINEAR",
     [{"id": "dosan", "start": "阿波池田", "end": "佃"}, "tokushima",
      {"id": "kotoku", "start": "佐古", "end": "徳島"}], ["#7E57C2", "#4527A0"]),
    ("mugi", "牟岐線 (徳島-阿波海南)", "LINEAR", ["mugi"], ["#FFB74D", "#E65100"]),
    ("yodo", "予土線 (窪川-宇和島)", "LINEAR",
     ["yodo", {"id": "yosan", "start": "北宇和島", "end": "宇和島"}], ["#81C784", "#2E7D32"]),
]

GENERIC = {
    "普通": ["#B0B0B0", "#969696"],
    "快速": ["#5BD1C4", "#00796B"],
    "区間快速": ["#8FC9FF", "#1565C0"],
    "準快速": ["#86D98A", "#2E7D32"],
    "急行": ["#FF9472", "#D84315"],
    "バス": ["#99E699", "#339933"],
}
NAMED = {
    "快速ラ・マルことひら": ["#F48FB1", "#880E4F"],
    "特急やくおうじ": ["#FFCC80", "#EF6C00"],
    "徳島バス": ["#99E699", "#339933"],
    "快速マリンライナー": ["#4DD0E1", "#00838F"],
    "快速サンポート": ["#80CBC4", "#00695C"],
    "快速サンポート南風リレー号": ["#A5D6A7", "#2E7D32"],
    "快速南風リレー号": ["#C5E1A5", "#558B2F"],
    "快速しんたろう": ["#80DEEA", "#0097A7"],
    "特急しおかぜ": ["#64B5F6", "#0D47A1"],
    "特急いしづち": ["#FFB74D", "#E65100"],
    "特急宇和海": ["#7986CB", "#283593"],
    "特急南風": ["#FF7B7B", "#C62828"],
    "特急しまんと": ["#F48FB1", "#AD1457"],
    "特急あしずり": ["#CE93D8", "#6A1B9A"],
    "特急うずしお": ["#4FC3F7", "#0277BD"],
    "特急剣山": ["#DCE775", "#827717"],
    "特急モーニングＥＸＰ高松": ["#FFF176", "#F9A825"],
    "特急モーニングＥＸＰ松山": ["#FFD54F", "#FF8F00"],
    "特急伊予灘ものがたり": ["#FFAB91", "#BF360C"],
    "特急四国まんなか千年ものがたり": ["#E6C875", "#8D6E00"],
    "特急志国土佐時代の夜明けのものがたり": ["#D7CCC8", "#4E342E"],
    "寝台特急サンライズ瀬戸": ["#FFCCBC", "#8E2430"],
}
TOURIST = json.loads((Path(__file__).parent / "tourist_trains.json").read_text(encoding="utf-8"))["types"]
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
            grp = "普通" if t == "普通" else ("快速")
            color[grp][t] = GENERIC[t]
        elif t in TOURIST:
            color["快速"][t] = TOURIST[t]
        elif t in NAMED:
            color["快速" if t.startswith("快速") or "バス" in t else "特急"][t] = NAMED[t]
        else:
            grp = "特急" if t.startswith("特急") else "快速"
            color[grp][t] = FALLBACK[fb % len(FALLBACK)]
            fb += 1
            print(f"  自動配色：{t}")
    color["観光列車"] = {t: color[grp].pop(t) for t in TOURIST for grp in list(color) if t in color[grp]}
    color = {k: v for k, v in color.items() if v}

    setting = {
        "system_id": "JR_Shikoku",
        "system_name": "四国旅客鉄道",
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
