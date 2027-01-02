#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_setting.py — 依拓樸與已轉換的時刻表產生 setting.json

- view_presets：PRESETS 手寫；time_stretch_ratio 依視圖總長 clamp(km/120, 0.35, 1.0)（同 JR_East）
- train_color：蒐集時刻表實際出現的種別，通用種別套日本線統一色票，特急依 NAMED，其餘自動配色

用法：py data/Japan/JR_Kyushu/script/build_setting.py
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
    ("kagoshima", "鹿児島本線 (門司港-博多-八代)", "LINEAR", ["kagoshima_main_n"], ["#F44336", "#B71C1C"]),
    ("kanmon", "關門・福北 (下關-小倉-博多)", "LINEAR",
     ["kanmon", {"id": "kagoshima_main_n", "start": "門司", "end": "博多"}], ["#FF7043", "#BF360C"]),
    ("kagoshima_s", "鹿児島本線 (川内-鹿児島中央-鹿児島)", "LINEAR", ["kagoshima_main_s"], ["#EF5350", "#C62828"]),
    ("nippo", "日豊本線 (小倉-大分-宮崎-鹿児島中央)", "LINEAR",
     ["nippo_main", {"id": "kagoshima_main_s", "start": "鹿児島", "end": "鹿児島中央"}], ["#2196F3", "#0D47A1"]),
    ("nagasaki", "長崎本線 (鳥栖-長崎)", "LINEAR", ["nagasaki_main"], ["#9C27B0", "#6A1B9A"]),
    ("nagasaki_old", "長崎本線 (喜々津-長与-浦上)", "LINEAR", ["nagasaki_old"], ["#BA68C8", "#7B1FA2"]),
    ("sasebo", "佐世保方面 (博多-鳥栖-佐世保)", "LINEAR",
     [{"id": "kagoshima_main_n", "start": "博多", "end": "鳥栖"},
      {"id": "nagasaki_main", "start": "鳥栖", "end": "江北"}, "sasebo"], ["#4CAF50", "#1B5E20"]),
    ("omura", "大村線 (早岐-諫早-長崎)", "LINEAR",
     ["omura", {"id": "nagasaki_main", "start": "諫早", "end": "長崎"}], ["#26C6DA", "#00838F"]),
    ("kyudai", "久大本線 (久留米-由布院-大分)", "LINEAR", ["kyudai"], ["#8BC34A", "#33691E"]),
    ("hohi", "豊肥本線 (大分-阿蘇-熊本)", "LINEAR", ["hohi"], ["#FF9800", "#E65100"]),
    ("hisatsu", "肥薩線 (八代-人吉-隼人)", "LINEAR", ["hisatsu"], ["#A1887F", "#4E342E"]),
    ("misumi", "三角線 (熊本-三角)", "LINEAR",
     [{"id": "kagoshima_main_n", "start": "熊本", "end": "宇土"}, "misumi"], ["#FFC107", "#FF8F00"]),
    ("ibusuki", "指宿枕崎線 (鹿児島中央-枕崎)", "LINEAR", ["ibusuki"], ["#FFD54F", "#F9A825"]),
    ("kitto", "吉都線 (吉松-都城)", "LINEAR", ["kitto"], ["#AED581", "#558B2F"]),
    ("nichinan", "日南線 (宮崎-志布志)", "LINEAR",
     [{"id": "nippo_main", "start": "宮崎", "end": "南宮崎"}, "nichinan"], ["#29B6F6", "#0277BD"]),
    ("miyazaki_airport", "宮崎空港線 (宮崎-宮崎空港)", "LINEAR",
     [{"id": "nippo_main", "start": "宮崎", "end": "南宮崎"},
      {"id": "nichinan", "start": "南宮崎", "end": "田吉"}, "miyazaki_airport"], ["#4FC3F7", "#01579B"]),
    ("fukuhoku", "福北豐線 (若松-折尾-直方-博多)", "LINEAR",
     [{"id": "chikuho", "start": "若松", "end": "桂川"}, "sasaguri",
      {"id": "kagoshima_main_n", "start": "吉塚", "end": "博多"}], ["#FFEB3B", "#F57F17"]),
    ("haruda", "筑豊本線 原田線 (桂川-原田)", "LINEAR",
     [{"id": "chikuho", "start": "桂川", "end": "原田"}], ["#DCE775", "#9E9D24"]),
    ("gotoji", "後藤寺線 (新飯塚-田川後藤寺)", "LINEAR", ["gotoji"], ["#FFAB91", "#D84315"]),
    ("hitahikosan", "日田彦山線・BRT (小倉-添田-日田)", "LINEAR",
     [{"id": "nippo_main", "start": "小倉", "end": "城野"}, "hitahikosan", "hitahikosan_brt"],
     ["#66BB6A", "#2E7D32"]),
    ("kashii", "香椎線 (西戸崎-宇美)", "LINEAR", ["kashii"], ["#90A4AE", "#455A64"]),
    ("chikuhi_e", "筑肥線 (姪浜-唐津-西唐津)", "LINEAR",
     ["chikuhi_e", {"id": "karatsu", "start": "唐津", "end": "西唐津"}], ["#5C6BC0", "#283593"]),
    ("chikuhi_w", "筑肥線 (唐津-山本-伊万里)", "LINEAR",
     [{"id": "karatsu", "start": "唐津", "end": "山本"}, "chikuhi_w"], ["#7986CB", "#303F9F"]),
    ("karatsu", "唐津線 (佐賀-西唐津)", "LINEAR",
     [{"id": "nagasaki_main", "start": "佐賀", "end": "久保田"}, "karatsu"], ["#4DB6AC", "#00695C"]),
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
    "特急３６ぷらす３": ["#D4AF6A", "#3E2723"],
    "特急かわせみ": ["#4DB6AC", "#004D40"],
    "特急サガントス号": ["#F06292", "#C2185B"],
    "BRTひこぼし": ["#99E699", "#339933"],
    "タクシー代行": ["#D7CCC8", "#8D6E63"],
    "快速シーサイドライナー": ["#4DD0E1", "#00838F"],
    "快速なのはな": ["#FFF176", "#F9A825"],
    "快速日南マリーン号": ["#80DEEA", "#0097A7"],
    "特急ハウステンボス(リレーかもめ)": ["#FFCC80", "#EF6C00"],
    "特急あそぼーい！": ["#FFE082", "#5D4037"],
    "特急九州横断特急": ["#EF9A9A", "#D32F2F"],
    "特急Ａ列車で行こう": ["#E6C875", "#8D6E00"],
    "特急ふたつ星４０４７": ["#FFF3D6", "#A1887F"],
    "特急指宿のたまて箱": ["#CFD8DC", "#263238"],
    "特急かわせみやませみ": ["#80CBC4", "#00695C"],
    "特急ソニック": ["#4D7CFF", "#1A237E"],
    "特急にちりん": ["#FF8A80", "#C62828"],
    "特急にちりんシーガイア": ["#FFAB91", "#BF360C"],
    "特急ひゅうが": ["#F48FB1", "#AD1457"],
    "特急きりしま": ["#CE93D8", "#6A1B9A"],
    "特急リレーかもめ": ["#E0E0E0", "#616161"],
    "特急みどり": ["#81C784", "#1B5E20"],
    "特急みどり(リレーかもめ)": ["#A5D6A7", "#2E7D32"],
    "特急ハウステンボス": ["#FFB74D", "#E65100"],
    "特急きらめき": ["#B3E5FC", "#0277BD"],
    "特急かささぎ": ["#B0BEC5", "#37474F"],
    "特急かいおう": ["#FFD54F", "#FF8F00"],
    "特急ゆふ": ["#E57373", "#B71C1C"],
    "特急ゆふいんの森": ["#4CAF50", "#33691E"],
}
NAMED.update(json.loads((Path(__file__).parent / "tourist_trains.json").read_text(encoding="utf-8"))["types"])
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
        elif t in NAMED:
            color["快速" if t.startswith("快速") else "特急"][t] = NAMED[t]
        else:
            grp = "特急" if t.startswith("特急") else "快速"
            color[grp][t] = FALLBACK[fb % len(FALLBACK)]
            fb += 1
            print(f"  自動配色：{t}")
    color = {k: v for k, v in color.items() if v}

    setting = {
        "system_id": "JR_Kyushu",
        "system_name": "九州旅客鉄道",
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
