# -*- coding: utf-8 -*-
"""
臺中捷運：TDX → topology.json、timetable_weekday/holiday.json（沒有時刻表，依班距預估）
    py data/Taiwan/TMRT/script/timetable.py              # 下載並轉換
    py data/Taiwan/TMRT/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SYS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tdx

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = SYS / "raw", SYS / "json"
load = lambda name: json.loads((RAW / f"raw_{name}.json").read_text(encoding="utf-8"))

SEGMENTS = [("green", "綠線", ["#A5D94C", "#5F9410"], ["G0", "G17"])]
KIND = "綠線（預估）"
# TDX 的班距（2024 年 4 月）還沒有的加密：2026-04-01 起平日 17:20～17:50 北上由 6 分縮短為 4 分 45 秒
BOOSTS = [("weekday", "G0", "17:20", "17:50", 4.75)]


def main():
    if "--offline" not in sys.argv:
        tdx.download("TMRT", RAW, ("StationOfLine", "Station", "S2STravelTime", "FirstLastTimetable", "Frequency"))
    segments, ids, codes_of = tdx.build_topology(load("StationOfLine"), load("Station"), SEGMENTS)
    s2s = load("S2STravelTime")
    runs, dwell = tdx.travel_times(s2s)
    # 兩個方向都有資料，各用各的
    runs.update({(t["FromStationID"], t["ToStationID"]): t["RunTime"] / 60 for x in s2s for t in x["TravelTimes"]})
    guess = tdx.estimate(codes_of["green"], runs, dwell, "G", load("Frequency"), load("FirstLastTimetable"), boosts=BOOSTS)
    trains = {day: [(c[0][2], KIND, "G", {}, [tdx.segment("green", [(ids[st], a, d) for st, a, d in c])]) for c in list_]
              for day, list_ in guess.items()}
    tdx.write(OUT, "TMRT", segments, trains)


if __name__ == "__main__":
    main()
