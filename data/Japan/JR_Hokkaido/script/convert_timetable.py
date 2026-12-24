#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json＋raw_dates.json（駅探）→ timetable_weekday/holiday.json

轉換邏輯在共用的 tools/ekitan.py；這裡只放 JR 北海道的設定：他社站歸屬、種別標籤。

用法：py data/Japan/JR_Hokkaido/script/convert_timetable.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

GENERIC_TYPES = {"普通", "快速", "区間快速", "特別快速", "臨時", "急行", "バス"}
# 有愛稱的快速：駅探只給愛稱，不寫種別
RAPID = {"なよろ": "快速なよろ", "しれとこ摩周号": "快速しれとこ摩周号", "ニセコライナー": "快速ニセコライナー",
         "きたみ": "快速きたみ", "大雪": "特別快速大雪", "はなさき": "快速はなさき", "ノサップ": "快速ノサップ"}
LIMITED = {"北斗", "すずらん", "おおぞら", "とかち", "カムイ", "ライラック", "宗谷", "サロベツ", "オホーツク"}
# 普通列車的はこだてライナー 標為「はこだてライナー」，快速的標為「快速はこだてライナー」
AS_IS = {"はこだてライナー", "ホームライナー", "赤い星", "流氷物語", "ＳＬ冬の湿原号"}      # 後三者是冬季觀光列車，種別未明，保留原名

OTHER_OPERATORS = {
    "道南いさりび鉄道": {
        "七重浜", "東久根別", "久根別", "清川口", "上磯", "茂辺地", "渡島当別", "釜谷", "泉沢", "札苅", "木古内"},
}
UNKNOWN = set()


def label_of(t):
    typ = (t["type"] or "普通").strip().replace("（", "(").replace("）", ")").replace("\u3000", "")
    if typ in RAPID:
        return RAPID[typ]
    if typ in LIMITED:
        return f"特急{typ}"
    if typ not in GENERIC_TYPES | AS_IS and not typ.startswith(("快速", "区間快速", "特別快速", "急行", "特急")):
        UNKNOWN.add(typ)
    return typ


if __name__ == "__main__":
    ekitan.configure(other_operators=OTHER_OPERATORS, other_paths={},
                     generic_types=GENERIC_TYPES, skip_types={"はやぶさ", "はやて"}, label_fn=label_of)
    ekitan.convert_system(JSON_DIR, link=True)
    if UNKNOWN:
        print(f"⚠️ 未分類的愛稱，請加進 RAPID／LIMITED：{sorted(UNKNOWN)}")
