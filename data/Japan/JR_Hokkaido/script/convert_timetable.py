#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json＋raw_dates.json（駅探）→ timetable_weekday/holiday.json

轉換邏輯在共用的 tools/ekitan.py；這裡只放 JR 北海道的設定：他社站歸屬、種別標籤。

用法：py data/Japan/JR_Hokkaido/script/convert_timetable.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402
import tourist_trains   # noqa: E402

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


def via_fujishiro(seg, ids):
    """下行、不停新函館北斗的車走藤城支線（七飯–大沼）：共用轉換把它派到本線、內插成「通過」新函館北斗，
    這裡在 七飯、大沼 切開，中間換成 fujishiro 段。"""
    a, hub, b = ids
    s = seg["s"]
    if seg["id"] != "hakodate" or hub not in s or seg["v"][s.index(hub)] != 2:
        return [seg]
    i = s.index(hub)
    if s[i - 1:i + 2] != [a, hub, b]:        # 上行（大沼→七飯）一律經新函館北斗
        return [seg]

    def piece(sid, idx):
        v = [2 if seg["v"][k] == 2 else 0 if n == 0 else 3 if n == len(idx) - 1 else 1 for n, k in enumerate(idx)]
        return {"id": sid, "s": [s[k] for k in idx], "t": [x for k in idx for x in seg["t"][2 * k:2 * k + 2]], "v": v}
    parts = [("hakodate", list(range(0, i))), ("fujishiro", [i - 1, i + 1]), ("hakodate", list(range(i + 1, len(s))))]
    return [piece(sid, idx) for sid, idx in parts if len(idx) > 1]


def apply_fujishiro():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    id_of = {st["name"]: st["id"] for seg in topo["segments"] for st in seg["stations"]}
    ids = [id_of[n] for n in ("七飯", "新函館北斗", "大沼")]
    for path in sorted((JSON_DIR / "timetable").glob("timetable_*.json")):
        trains, moved = json.load(open(path, encoding="utf-8")), []
        for t in trains:
            segs = [p for seg in t["segments"] for p in via_fujishiro(seg, ids)]
            if any(p["id"] == "fujishiro" for p in segs):
                moved.append(t["no"])
            t["segments"] = segs
        json.dump(trains, open(path, "w", encoding="utf-8"), ensure_ascii=False)
        print(f"🛤️  {path.name}：走藤城支線 {moved}")


if __name__ == "__main__":
    ekitan.configure(other_operators=OTHER_OPERATORS, other_paths={},
                     generic_types=GENERIC_TYPES, skip_types={"はやぶさ", "はやて"}, label_fn=label_of)
    ekitan.convert_system(JSON_DIR, link=True)
    apply_fujishiro()
    tourist_trains.apply(JSON_DIR.parent)          # 手寫的觀光列車與行駛日（script/tourist_trains.json）
    if UNKNOWN:
        print(f"⚠️ 未分類的愛稱，請加進 RAPID／LIMITED：{sorted(UNKNOWN)}")
