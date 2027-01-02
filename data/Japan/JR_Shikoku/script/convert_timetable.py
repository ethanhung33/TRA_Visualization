#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json＋raw_dates.json（駅探）→ timetable_weekday/holiday.json

轉換邏輯在共用的 tools/ekitan.py；這裡只放 JR 四國的設定：他社站歸屬、種別標籤。

用法：py data/Japan/JR_Shikoku/script/convert_timetable.py
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402
import tourist_trains   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

GENERIC_TYPES = {"普通", "快速", "区間快速", "臨時", "急行", "バス", "徳島バス"}
RAPID = {"マリンライナー", "サンポート", "サンポート南風リレー号", "南風リレー号", "しんたろう", "やたろう", "ラ・マルことひら"}   # 有愛稱的快速
OTHER_OPERATORS = {
    "JR西日本": {
        "岡山", "大元", "備前西市", "妹尾", "備中箕島", "早島", "久々原", "茶屋町", "植松", "木見", "上の町",
        "姫路", "三ノ宮", "大阪"},
    "土佐くろしお鉄道": {
        "後免町", "立田", "のいち", "よしかわ", "あかおか", "香我美", "夜須", "西分", "和食", "赤野", "穴内",
        "球場前", "あき総合病院前", "安芸", "伊尾木", "下山", "唐浜", "安田", "田野", "奈半利",
        "荷稲", "伊与喜", "土佐佐賀", "佐賀公園", "土佐白浜", "有井川", "土佐上川口", "海の王迎", "浮鞭",
        "土佐入野", "西大方", "古津賀", "中村", "具同", "国見", "有岡", "工業団地", "平田", "東宿毛", "宿毛"},
}
OTHER_PATHS = {"JR西日本": "data/Japan/JR_West/"}
SUB_TYPES = {"特急いしづち"}      # 與しおかぜ併結時只留獨走段（高松–宇多津／多度津）


def label_of(t):
    typ = (t["type"] or "普通").strip().replace("（", "(").replace("）", ")")
    typ = re.sub(r"^内子線経由|^伊予長浜経由", "", typ)
    if "ものがたり" in typ:                       # 各編（大洲編、立志の抄…）同一列車
        typ = re.sub(r"\(.*\)$", "", typ)
    if typ.startswith("サンライズ"):
        return f"寝台特急{typ}"
    if typ in RAPID:
        return f"快速{typ}"
    if typ in GENERIC_TYPES or typ.startswith(("快速", "急行", "特急", "寝台特急")):
        return typ
    return f"特急{typ}"


if __name__ == "__main__":
    ekitan.configure(other_operators=OTHER_OPERATORS, other_paths=OTHER_PATHS,
                     generic_types=GENERIC_TYPES, skip_types=set(), label_fn=label_of)
    ekitan.convert_system(JSON_DIR, link=True, sub_types=SUB_TYPES)
    tourist_trains.apply(JSON_DIR.parent)
