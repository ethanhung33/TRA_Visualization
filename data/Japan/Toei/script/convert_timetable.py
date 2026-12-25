#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — ODPT TrainTimetable → 「車次為中心」格式

- 直通他社（京急・京成・北総、東急・相鉄、京王）的車在 ODPT 只有都営區間的時刻，畫到邊界站為止。
- 不同路線會用到相同番号（973K 同時在浅草線與新宿線）→ 重複者加「|線」後綴，前端只顯示 | 之前。
- 都電的番号是 ODPT 自編（ODPT0059），不是真的列車番号 → 讓「|」之前留空，畫面不顯示。
- 都電週六與假日班表不同 → 都放在 timetable_holiday.json，以 day_kind 區分（core.js 依日期篩選）。
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from interpolate_passes import PassInterpolator   # noqa: E402


try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
SEGS = {"Asakusa": ["asakusa"], "Mita": ["mita"], "Shinjuku": ["shinjuku"], "Oedo": ["oedo_east", "oedo_main"],
        "Arakawa": ["arakawa"], "NipporiToneri": ["nippori_toneri"]}
FILES = {"Weekday": ("weekday", None), "SaturdayHoliday": ("holiday", None),
         "Saturday": ("holiday", "saturday"), "Holiday": ("holiday", "holiday")}
DAY_START = 180        # 3:00 前的時刻算前一天的深夜


def load(name):
    return json.loads((JSON_DIR / name).read_text(encoding="utf-8"))


def minute(text):
    h, m = map(int, text.split(":"))
    v = h * 60 + m
    return v + 1440 if v < DAY_START else v


def main():
    topo, meta = load("topology.json"), load("raw_railway.json")
    seg_ids = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in topo["segments"]}
    names = {s["owl:sameAs"]: s["dc:title"].replace("ヶ", "ケ") for s in meta["stations"]}
    kinds = {t["owl:sameAs"]: t["dc:title"].replace("普通", "各駅停車") for t in meta["types"]}
    ip = PassInterpolator(topo)
    out, stats = {"weekday": [], "holiday": []}, Counter()
    for t in load("raw_timetable.json"):
        line = t["odpt:railway"].split(".")[-1]
        stops = []
        for o in t["odpt:trainTimetableObject"]:
            arr, dep = o.get("odpt:arrivalTime"), o.get("odpt:departureTime")
            a, d = minute(arr or dep), minute(dep or arr)
            stops.append((names[o.get("odpt:departureStation") or o["odpt:arrivalStation"]], a, d))
        segments = []
        for (a, a0, a1), (b, b0, b1) in zip(stops, stops[1:]):
            both = [s for s in SEGS[line] if a in seg_ids[s] and b in seg_ids[s]]
            # 大江戸線 都庁前、清澄白河 兩段都有：沿用目前的段，否則取相鄰的那一段
            keep = segments[-1]["id"] if segments else None
            idx = {s: abs(list(seg_ids[s]).index(a) - list(seg_ids[s]).index(b)) for s in both}
            seg = min(both, key=lambda s: (idx[s], s != keep))
            if not segments or segments[-1]["id"] != seg:
                segments.append({"id": seg, "s": [seg_ids[seg][a]], "t": [a0, a1], "v": [1]})
            segments[-1]["s"].append(seg_ids[seg][b])
            segments[-1]["t"] += [b0, b1]
            segments[-1]["v"].append(1)
        for g in segments:
            g["v"][0], g["v"][-1] = 0, 3
        day, kind = FILES[t["odpt:calendar"].split(":")[1]]
        train = {"no": t["odpt:trainNumber"], "type": kinds[t["odpt:trainType"]], "segments": segments}
        if kind:
            train["day_kind"] = kind
        ip.process_train(train)
        train["_line"] = line
        out[day].append(train)
        stats[day, line] += 1
    for day, trains in out.items():
        count = Counter(t["no"] for t in trains)
        for t in trains:
            line = t.pop("_line")
            if line == "Arakawa":
                t["no"] = f"|{t['no']}|{t.get('day_kind', '')}"
            elif count[t["no"]] > 1:
                t["no"] += f"|{line}"
        assert len({t["no"] for t in trains}) == len(trains), "列車主鍵重複"
        trains.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(trains, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(day, len(trains), {k[1]: n for k, n in stats.items() if k[0] == day}, dict(Counter(t["type"] for t in trains)))


if __name__ == "__main__":
    main()
