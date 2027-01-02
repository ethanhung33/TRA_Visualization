#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json＋raw_dates.json（駅探）→ timetable_weekday/holiday.json

轉換邏輯在共用的 tools/ekitan.py；這裡只放 JR 九州的設定：他社站歸屬、種別標籤，
以及筑肥線直通地下鐵時的「博多」（地下鐵站，與 JR 博多 同名但不相連）。

用法：py data/Japan/JR_Kyushu/script/convert_timetable.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402
import tourist_trains   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

GENERIC_TYPES = {"普通", "快速", "区間快速", "準快速", "特別快速", "臨時", "急行", "バス"}
SKIP_TYPES = {"のぞみ", "ひかり", "こだま", "みずほ", "さくら", "つばめ", "かもめ",    # 新幹線另有系統
              "通勤ライナー"}                                                    # 山陽線（糸崎〜岩国）
TYPE_ALIAS = {
    "各駅停車": "普通",
    "ひこぼし": "BRTひこぼし",
    "タクシー代行運転": "タクシー代行",
}
RAPID = {"シーサイドライナー", "なのはな", "日南マリーン号"}      # 有愛稱的快速
SUB_TYPES = {"特急ハウステンボス", "特急ハウステンボス(リレーかもめ)"}    # 與みどり併結時只留獨走段

SUBWAY = {"室見", "藤崎", "西新", "唐人町", "大濠公園", "赤坂", "天神", "中洲川端", "祇園",
          "地下鉄博多", "東比恵", "福岡空港"}
OTHER_OPERATORS = {
    "福岡市地下鐵": SUBWAY,
    "肥薩おれんじ鉄道": {
        "肥後高田", "日奈久温泉", "肥後二見", "上田浦", "たのうら御立岬公園", "肥後田浦", "海浦", "佐敷",
        "湯浦", "津奈木", "新水俣", "水俣", "袋", "米ノ津", "出水", "西出水", "高尾野", "野田郷", "折口",
        "阿久根", "牛ノ浜", "薩摩大川", "西方", "薩摩高城", "草道", "上川内"},
    "南阿蘇鉄道": {
        "長陽", "加勢", "阿蘇下田城", "南阿蘇水の生まれる里白水高原", "中松", "阿蘇白川", "南阿蘇白川水源",
        "見晴台", "高森"},
}
OTHER_PATHS = {"JR西日本": "data/Japan/JR_West/", "肥薩おれんじ鉄道": "data/Japan/Hisatsu_Orange/"}

_to_stops = ekitan.to_stops


# 熊本–鹿児島中央 之間只記起訖的列車（３６ぷらす３）走肥薩おれんじ鉄道，不是停駛的肥薩線。
# 補上通過站（距熊本的里程，時刻依里程內插）讓派段走對路
VIA_ORANGE = [("八代", 35.7), ("出水", 101.0), ("川内", 152.6)]
VIA_KM = 198.7


def add_via(stops):
    out = stops[:1]
    for a, b in zip(stops, stops[1:]):
        ends = (a["sta"], b["sta"])
        if ends in (("熊本", "鹿児島中央"), ("鹿児島中央", "熊本")):
            fwd = ends[0] == "熊本"
            for sta, km in VIA_ORANGE if fwd else VIA_ORANGE[::-1]:
                t = round(a["dep"] + (b["arr"] - a["dep"]) * (km if fwd else VIA_KM - km) / VIA_KM)
                out.append({**a, "sta": sta, "arr": t, "dep": t, "pass": True})
        out.append(b)
    return out


def to_stops(raw_stops):
    out = add_via(_to_stops(raw_stops))
    if any(s["sta"] in SUBWAY for s in out):
        for s in out:
            if s["sta"] == "博多":
                s["sta"] = "地下鉄博多"
    return out


def label_of(t):
    typ = (t["type"] or "普通").strip().replace("（", "(").replace("）", ")")
    typ = typ.removeprefix("長与経由").replace("\u3000", "")          # 站頁上的「長与経由普通」
    typ = TYPE_ALIAS.get(typ, typ)
    if typ in RAPID:
        return f"快速{typ}"
    if typ in GENERIC_TYPES or typ in TYPE_ALIAS.values() or typ.startswith(("快速", "急行", "特急")):
        return typ
    return f"特急{typ}"


if __name__ == "__main__":
    ekitan.to_stops = to_stops
    ekitan.configure(other_operators=OTHER_OPERATORS, other_paths=OTHER_PATHS,
                     generic_types=GENERIC_TYPES, skip_types=SKIP_TYPES, label_fn=label_of)
    ekitan.convert_system(JSON_DIR, link=True, sub_types=SUB_TYPES)
    tourist_trains.apply(JSON_DIR.parent)
