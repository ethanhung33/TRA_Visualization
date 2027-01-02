#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
raw_timetable.json＋raw_dates.json → timetable_weekday/holiday.json（tools/ekitan.py）

直通 JR 中央線的區間（is_other）依 JR_East 拓樸的站名歸屬。之後再改兩件駅探看不出來的事：
臨時的 富士回遊 開到哪一天（seasonal）、寿駅 工程那天早上的停駛（suspend）。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
JAPAN = JSON_DIR.parents[1]
NEIGHBORS = [
    ("JR東日本", "data/Japan/JR_East/"),
]
KINDS = ("weekday", "holiday")
SEASONAL = ("8193M", "8194M", "9181M", "9178M")      # 富士回遊 93・94・81・78号
REPLACES = {"793": "8193M", "794": "8194M"}          # フジサン特急 93・94号：富士回遊 沒開的平日才開
# 寿駅 月台工程：始發到 8:00 河口湖–谷村町 停駛（https://www.fujikyu-railway.jp/news/fujikyu-bus-notice.php）
# 公告的接續電車是 谷村町 起訖的這幾班，其餘整班停駛；東京直通也不開，所以只留 谷村町–大月
WORKS_DAY, WORKS_END = "2027-02-21", "谷村町"
WORKS_CUT, WORKS_OFF = ("1", "3", "5", "2726M", "2818M", "4", "8"), ("2", "6")


def label(t):
    """富士回遊 的名稱與 JR_East 一致；フジサン特急、富士山ビュー特急 本身就是車種名稱"""
    typ = (t["type"] or "普通").strip()
    return "特急富士回遊" if typ.startswith("富士回遊") else typ


def seasonal(days):
    """逐日掃描只到公布的最後一天，期間內都開的車會被當成每天行駛，之後也一直出現 → 行駛日改用 JR 官網的"""
    for kind in KINDS:
        jr = {t["no"].split("|")[0]: t.get("dates") for t in json.loads(
            (JAPAN / f"JR_East/json/timetable/timetable_{kind}.json").read_text(encoding="utf-8")) if t["type"] == "特急富士回遊"}
        for t in days[kind]:
            if t["no"] in SEASONAL:
                if not jr.get(t["no"]):
                    sys.exit(f"❌ JR_East 的 {t['no']} 沒有行駛日，先重轉 JR_East")
                t.pop("exclude_dates", None)
                t["operation"], t["dates"] = "irregular", jr[t["no"]]
            elif t["no"] in REPLACES:
                t.pop("operation", None)
                t.pop("dates", None)
                t["exclude_dates"] = jr[REPLACES[t["no"]]]


def suspend(trains, border):
    """工程當天：停駛的排除，只開一段的另存一筆（主鍵加日期，前端只顯示 | 之前）"""
    found = {t["no"]: t for t in trains}
    for no in (*WORKS_CUT, *WORKS_OFF):
        t = found[no]
        t["exclude_dates"] = sorted({*t.get("exclude_dates", []), WORKS_DAY})
        if no in WORKS_OFF:
            continue
        seg = next(s for s in t["segments"] if not s.get("is_other"))
        i = seg["s"].index(border)
        a, z = (0, i) if seg["s"][0] == "FJ_001" else (i, len(seg["s"]) - 1)
        v = seg["v"][a:z + 1]
        v[0], v[-1] = 0, 3
        trains.append({"no": f"{no}|{WORKS_DAY}", "type": t["type"], "operation": "irregular", "dates": [WORKS_DAY],
                       "segments": [{"id": seg["id"], "s": seg["s"][a:z + 1], "t": seg["t"][2 * a:2 * z + 2], "v": v}]})


if __name__ == "__main__":
    ops = ekitan.neighbor_stations(JSON_DIR, NEIGHBORS)
    ekitan.configure(other_operators=ops, other_paths={n: p for n, p, *_ in NEIGHBORS}, label_fn=label)
    ekitan.convert_system(JSON_DIR, link=True)
    paths = {k: JSON_DIR / f"timetable/timetable_{k}.json" for k in KINDS}
    days = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in paths.items()}
    seasonal(days)
    topo = json.loads((JSON_DIR / "topology.json").read_text(encoding="utf-8"))
    suspend(days["holiday"], next(s["id"] for s in topo["segments"][0]["stations"] if s["name"] == WORKS_END))
    for k, p in paths.items():
        p.write_text(json.dumps(days[k], ensure_ascii=False), encoding="utf-8")
    print(f"📅 富士回遊 臨時班次的行駛日取自 JR_East；{WORKS_DAY} 停駛 {len(WORKS_OFF)} 班、只開 {WORKS_END}–大月 {len(WORKS_CUT)} 班")
