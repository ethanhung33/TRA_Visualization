#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_setting.py — 依拓樸與已轉換的時刻表產生 setting.json

- view_presets：PRESETS 手寫；time_stretch_ratio 依視圖總長 clamp(km/120, 0.35, 1.0)（同 JR_East）
- train_color：蒐集時刻表實際出現的種別，通用種別套日本線統一色票，特急依 NAMED，其餘自動配色

用法：py data/Japan/JR_Hokkaido/script/build_setting.py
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
    ("hokuto", "特急北斗 (函館-東室蘭-札幌)", "LINEAR",
     [{"id": "hakodate", "start": "函館", "end": "長万部"}, {"id": "muroran", "start": "長万部", "end": "沼ノ端"},
      "chitose", {"id": "hakodate", "start": "白石", "end": "札幌"}], ["#5C6BC0", "#283593"]),
    ("airport", "エアポート (小樽-札幌-新千歳空港)", "LINEAR",
     [{"id": "hakodate", "start": "小樽", "end": "白石"}, {"id": "chitose", "start": "白石", "end": "南千歳"},
      {"id": "chitose_airport", "start": "南千歳", "end": "新千歳空港"}], ["#F44336", "#B71C1C"]),
    ("hakodate_c", "函館本線 (小樽-札幌-旭川)", "LINEAR",
     [{"id": "hakodate", "start": "小樽", "end": "旭川"}], ["#FF7043", "#BF360C"]),
    ("chitose", "千歳線・室蘭本線 (札幌-苫小牧-室蘭)", "LINEAR",
     [{"id": "hakodate", "start": "札幌", "end": "白石"}, {"id": "chitose", "start": "白石", "end": "沼ノ端"},
      {"id": "muroran", "start": "沼ノ端", "end": "東室蘭"},
      {"id": "muroran_branch", "start": "東室蘭", "end": "室蘭"}], ["#26C6DA", "#00838F"]),
    ("sassho", "学園都市線 (札幌-北海道医療大学)", "LINEAR",
     [{"id": "hakodate", "start": "札幌", "end": "桑園"}, "sassho"], ["#8BC34A", "#33691E"]),
    ("hakodate_s", "函館本線 (函館-大沼公園-長万部)", "LINEAR",
     [{"id": "hakodate", "start": "函館", "end": "長万部"}], ["#EF5350", "#C62828"]),
    ("hakodate_sawara", "函館本線 砂原支線 (函館-渡島砂原-森)", "LINEAR",
     [{"id": "hakodate", "start": "函館", "end": "大沼"}, "hakodate_sawara"], ["#E57373", "#8E0000"]),
    ("hakodate_m", "函館本線 山線 (長万部-倶知安-小樽)", "LINEAR",
     [{"id": "hakodate", "start": "長万部", "end": "小樽"}], ["#A1887F", "#4E342E"]),
    ("muroran", "室蘭本線 (長万部-苫小牧-岩見沢)", "LINEAR", ["muroran"], ["#2196F3", "#0D47A1"]),
    ("hidaka", "日高本線 (苫小牧-鵡川)", "LINEAR", ["hidaka"], ["#4DB6AC", "#00695C"]),
    ("ozora", "石勝線・根室本線 (札幌-帯広-釧路)", "LINEAR",
     [{"id": "hakodate", "start": "札幌", "end": "白石"}, {"id": "chitose", "start": "白石", "end": "南千歳"},
      "sekisho", {"id": "nemuro_e", "start": "新得", "end": "釧路"}], ["#29B6F6", "#0277BD"]),
    ("nemuro", "根室本線 (新得-釧路-根室)", "LINEAR", ["nemuro_e"], ["#4CAF50", "#1B5E20"]),
    ("hanasaki", "花咲線 (釧路-根室)", "LINEAR",
     [{"id": "nemuro_e", "start": "釧路", "end": "根室"}], ["#F06292", "#AD1457"]),
    ("nemuro_w", "根室本線 (滝川-富良野)", "LINEAR", ["nemuro_w"], ["#AED581", "#558B2F"]),
    ("furano", "富良野線 (旭川-富良野)", "LINEAR", ["furano"], ["#BA68C8", "#7B1FA2"]),
    ("soya", "宗谷本線 (旭川-稚内)", "LINEAR", ["soya"], ["#9C27B0", "#6A1B9A"]),
    ("soya_ltd", "特急宗谷 (札幌-旭川-稚内)", "LINEAR",
     [{"id": "hakodate", "start": "札幌", "end": "旭川"}, "soya"], ["#7E57C2", "#4527A0"]),
    ("sekihoku", "石北本線 (旭川-北見-網走)", "LINEAR",
     [{"id": "soya", "start": "旭川", "end": "新旭川"}, "sekihoku"], ["#FF9800", "#E65100"]),
    ("okhotsk", "特急オホーツク (札幌-旭川-網走)", "LINEAR",
     [{"id": "hakodate", "start": "札幌", "end": "旭川"}, {"id": "soya", "start": "旭川", "end": "新旭川"},
      "sekihoku"], ["#FFC107", "#FF8F00"]),
    ("senmo", "釧網本線 (釧路-網走)", "LINEAR",
     [{"id": "nemuro_e", "start": "釧路", "end": "東釧路"}, "senmo"], ["#66BB6A", "#2E7D32"]),
]

GENERIC = {
    "普通": ["#B0B0B0", "#969696"],
    "快速": ["#5BD1C4", "#00796B"],
    "特別快速": ["#FFCA5F", "#EF6C00"],
    "区間快速": ["#8FC9FF", "#1565C0"],
    "準快速": ["#86D98A", "#2E7D32"],
    "急行": ["#FF9472", "#D84315"],
    "バス": ["#99E699", "#339933"],
}
NAMED = {
    "快速エアポート": ["#5BD1C4", "#00796B"],
    "特別快速エアポート": ["#FFCA5F", "#EF6C00"],
    "区間快速エアポート": ["#8FC9FF", "#1565C0"],
    "はこだてライナー": ["#D1A3FF", "#7B1FA2"],
    "快速はこだてライナー": ["#B98EFF", "#6A1B9A"],
    "快速ニセコライナー": ["#A5D6A7", "#2E7D32"],
    "赤い星": ["#FF5252", "#B71C1C"],
    "流氷物語": ["#B3E5FC", "#0277BD"],
    "ＳＬ冬の湿原号": ["#D7CCC8", "#3E2723"],
    "快速はなさき": ["#F48FB1", "#AD1457"],
    "快速ノサップ": ["#FFAB91", "#BF360C"],
    "ホームライナー": ["#E6C875", "#8D6E00"],
    "快速なよろ": ["#80DEEA", "#0097A7"],
    "快速きたみ": ["#FFCC80", "#EF6C00"],
    "快速しれとこ摩周号": ["#80CBC4", "#00695C"],
    "特別快速大雪": ["#FFF176", "#F9A825"],
    "特急北斗": ["#8C9EFF", "#283593"],
    "特急すずらん": ["#F48FB1", "#AD1457"],
    "特急おおぞら": ["#4FC3F7", "#01579B"],
    "特急とかち": ["#81C784", "#1B5E20"],
    "特急カムイ": ["#B0BEC5", "#37474F"],
    "特急ライラック": ["#C5E1A5", "#558B2F"],
    "特急宗谷": ["#B39DDB", "#4527A0"],
    "特急サロベツ": ["#CE93D8", "#7B1FA2"],
    "特急オホーツク": ["#FFB74D", "#E65100"],
}
SIGHTSEEING = {"赤い星", "流氷物語", "ＳＬ冬の湿原号"}      # 自成一組，不歸快速或特急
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

    color = {"普通": {}, "快速": {}, "特急": {}, "観光列車": {}}
    fb = 0
    for t in sorted(types):
        if t in GENERIC:
            grp = "普通" if t == "普通" else ("快速")
            color[grp][t] = GENERIC[t]
        elif t in NAMED:
            color["観光列車" if t in SIGHTSEEING else "特急" if t.startswith("特急") else "快速"][t] = NAMED[t]
        else:
            grp = "特急" if t.startswith("特急") else "快速"
            color[grp][t] = FALLBACK[fb % len(FALLBACK)]
            fb += 1
            print(f"  自動配色：{t}")
    color = {k: v for k, v in color.items() if v}

    setting = {
        "system_id": "JR_Hokkaido",
        "system_name": "北海道旅客鉄道",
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
