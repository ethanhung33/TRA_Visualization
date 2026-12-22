#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_setting.py — 名鐵的車種顏色與路線視圖 → json/setting.json"""
import sys
import json
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

OUT = Path(__file__).parent.parent / "json" / "setting.json"


def part(sid, start, end):
    return {"id": sid, "start": start, "end": end}


MAIN = "nagoya_main_line"
# key: (名稱, lines, 按鈕色)
PRESETS = {
    "nagoya": ("名古屋本線 (豊橋-名鉄岐阜)", [MAIN], ["#F44336", "#B71C1C"]),
    "inuyama": ("犬山線・各務原線 (神宮前-犬山-名鉄岐阜)",
                [part(MAIN, "神宮前", "東枇杷島"), "inuyama_line", "kakamigahara_line"], ["#4CAF50", "#2E7D32"]),
    "tokoname_airport": ("常滑線・空港線 (名鉄名古屋-中部国際空港)",
                         [part(MAIN, "神宮前", "名鉄名古屋"), "tokoname_line", "airport_line"], ["#2196F3", "#1565C0"]),
    "kowa": ("河和線 (名鉄名古屋-太田川-河和)",
             [part(MAIN, "神宮前", "名鉄名古屋"), part("tokoname_line", "神宮前", "太田川"), "kowa_line"],
             ["#00BCD4", "#00838F"]),
    "chita_new": ("知多新線 (太田川-富貴-内海)",
                  [part("kowa_line", "太田川", "富貴"), "chita_new_line"], ["#009688", "#004D40"]),
    "nishio_gamagori": ("西尾線・蒲郡線 (新安城-蒲郡)", ["nishio_line", "gamagori_line"], ["#FF9800", "#E65100"]),
    "toyokawa": ("豊川線 (国府-豊川稲荷)", ["toyokawa_line"], ["#FFC300", "#C79E00"]),
    "mikawa_kaisen": ("三河線 (知立-碧南)", ["mikawa_line_kaisen"], ["#FF5722", "#BF360C"]),
    "mikawa_yamasen": ("三河線 (知立-猿投)", ["mikawa_line_yamasen"], ["#795548", "#4E342E"]),
    "toyota": ("豊田線 (赤池-豊田市)",
               ["toyota_line", part("mikawa_line_yamasen", "梅坪", "豊田市")], ["#33CCFF", "#1A1AFF"]),
    "tsushima": ("津島線・尾西線 (名鉄名古屋-津島-弥富)",
                 [part(MAIN, "名鉄名古屋", "須ケ口"), "tsushima_line", part("bisai_line", "弥富", "津島")],
                 ["#9C27B0", "#7B1FA2"]),
    "bisai": ("尾西線 (弥富-名鉄一宮-玉ノ井)", ["bisai_line"], ["#673AB7", "#4527A0"]),
    "hiromi": ("広見線 (犬山-御嵩)", ["hiromi_line"], ["#CDDC39", "#827717"]),
    "komaki": ("小牧線 (上飯田-犬山)", ["komaki_line"], ["#E91E63", "#C2185B"]),
    "takehana_hashima": ("竹鼻線・羽島線 (名鉄岐阜-笠松-新羽島)",
                         [part(MAIN, "笠松", "名鉄岐阜"), "takehana_line", "hashima_line"], ["#607D8B", "#263238"]),
    "seto": ("瀬戸線 (栄町-尾張瀬戸)", ["seto_line"], ["#3F51B5", "#1A237E"]),
    "chikko": ("築港線 (大江-東名古屋港)", ["chikko_line"], ["#9E9E9E", "#616161"]),
}

COLORS = {
    "特急": {
        "ミュースカイ": ["#66C2FF", "#0082CC"],
        "快速特急": ["#FF6E9C", "#AD1457"],
        "特急": ["#FF7B7B", "#C62828"],
    },
    "急行": {
        "快速急行": ["#FFCA5F", "#EF6C00"],
        "急行": ["#FF9472", "#D84315"],
    },
    "準急": {"準急": ["#86D98A", "#2E7D32"]},
    "普通": {
        "普通": ["#B0B0B0", "#969696"],
        "普通（不定期）": ["#D8C9A8", "#A1887F"],
    },
}

setting = {
    "system_id": "Meitetsu",
    "system_name": "名古屋鉄道",
    "data_fetch_strategy": "WEEKEND_FILE",
    "calendar_type": "WEEKDAY_BITMAP",
    "time_stretch_ratio": 0.5,
    "show_train_id": True,
    "timezone_offset": 9,
    "holiday_calendar": "data/Japan/holidays.json",
    "view_presets": {k: {"name": n, "lines": ls, "view_type": "LINEAR", "button_color": c}
                     for k, (n, ls, c) in PRESETS.items()},
    "train_color": COLORS,
}

if __name__ == "__main__":
    OUT.write_text(json.dumps(setting, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"📄 {OUT}：{len(PRESETS)} 個視圖")
