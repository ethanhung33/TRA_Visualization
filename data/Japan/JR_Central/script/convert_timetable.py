#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json（駅探）→ timetable_weekday/holiday.json

轉換邏輯在共用的 tools/ekitan.py（派段、is_other、運転日、撞號、特定日車兩檔互補）；
這裡只放 JR 東海的設定：他社站歸屬與種別標籤規則。

用法：py data/Japan/JR_Central/script/convert_timetable.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

# 駅探的種別欄：這些是通用種別，其餘（しなの・ひだ・南紀…）是特急愛称
GENERIC_TYPES = {"普通", "快速", "区間快速", "新快速", "特別快速", "ホームライナー",
                 "快速みえ", "臨時", "急行"}
SKIP_TYPES = {"のぞみ", "ひかり", "こだま"}   # 新幹線另有系統

# 他社直通區間的站 → operator（未收錄者歸「他社線」）
OTHER_OPERATORS = {
    "JR東日本": {"東京", "品川", "新橋", "川崎", "横浜", "大船", "藤沢", "茅ケ崎", "平塚",
                "小田原", "湯河原", "真鶴", "根府川", "早川", "鴨宮", "二宮", "大磯",
                "岡谷", "川岸", "上諏訪", "下諏訪", "茅野", "みどり湖", "松本", "南松本",
                "平田", "村井", "広丘", "篠ノ井", "明科", "長野", "聖高原", "白馬",
                "信濃大町", "穂高", "豊科", "小淵沢", "新宿", "八王子", "立川",
                "辻堂", "戸塚", "上野", "尾久", "赤羽", "浦和", "さいたま新都心", "大宮",
                "土呂", "東大宮", "蓮田", "白岡", "新白岡", "久喜", "東鷲宮", "栗橋", "古河",
                "野木", "間々田", "小山", "小金井", "田沢", "西条", "坂北", "冠着", "姨捨",
                "稲荷山", "今井", "川中島", "安茂里", "宇都宮", "雀宮", "自治医大", "石橋"},
    "JR西日本": {"大阪", "新大阪", "京都", "草津", "彦根", "南彦根", "長浜", "敦賀",
                "近江八幡", "野洲", "守山", "加茂", "柘植", "関", "伊賀上野", "新宮",
                "紀伊勝浦", "白浜", "富山", "越中八尾", "速星", "西富山", "婦中鵜坂",
                "笹津", "楡原", "東八尾", "千里", "金沢", "福井", "姫路", "岡山",
                "倉敷", "備中高梁", "新見", "米子", "安来", "松江", "出雲市", "高松", "坂出",
                "宇多津", "児島", "三ノ宮", "神戸", "加古川", "相生", "鳥取", "津山"},
    "伊豆箱根鉄道": {"三島田町", "大場", "伊豆長岡", "大仁", "修善寺", "三島広小路",
                   "三島二日町", "伊豆仁田", "原木", "韮山", "田京", "牧之郷"},
    "小田急電鉄": {"秦野", "本厚木", "相模大野", "新百合ケ丘", "町田", "新松田", "開成"},
    "愛知環状鉄道": {"中水野", "瀬戸市", "瀬戸口", "山口", "八草", "篠原", "保見",
                   "貝津", "四郷", "新豊田", "三河豊田", "岡崎", "北岡崎", "大門"},
    "伊勢鉄道": {"河原田", "鈴鹿", "中瀬古", "伊勢上野", "玉垣", "鈴鹿サーキット稲生",
                "徳田", "中野", "河芸", "東一身田"},
    "あいの風とやま鉄道": {"高岡"},
}
OTHER_PATHS = {"JR東日本": "data/Japan/JR_East/", "JR西日本": "data/Japan/JR_West/", "小田急電鉄": "data/Japan/Odakyu/"}


def label_of(t):
    typ = (t["type"] or "普通").strip()
    if typ in GENERIC_TYPES:
        return typ
    if typ.startswith("ホームライナー"):
        return "ホームライナー"
    if typ == "みえ":
        return "快速みえ"
    if typ.startswith(("快速", "寝台特急", "急行")):
        return typ
    return typ if typ.startswith("特急") else f"特急{typ}"



if __name__ == "__main__":
    ekitan.configure(other_operators=OTHER_OPERATORS, other_paths=OTHER_PATHS,
                     generic_types=GENERIC_TYPES, skip_types=SKIP_TYPES, label_fn=label_of, skip_tx=("10102",))      # ふじさん 在小田急站頁上的另一個番号（0402M＝2M）
    ekitan.convert_system(JSON_DIR)
