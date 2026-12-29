# -*- coding: utf-8 -*-
"""
高雄捷運（紅線、橘線、環狀輕軌）：TDX → topology.json、timetable_weekday/holiday.json
    py data/Taiwan/KRTC/script/timetable.py              # 下載並轉換
    py data/Taiwan/KRTC/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
"""
import json
import sys
import time
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[4]
SYS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tdx

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = SYS / "raw", SYS / "json"
DATASETS = ("StationOfLine", "Station", "StationTimeTable")
# 紅線、橘線在 TDX 是 KRTC，輕軌是 KLRT
load = lambda name, op="": json.loads((RAW / f"raw_{op}{name}.json").read_text(encoding="utf-8"))

# 輕軌繞一圈回到 C1：終點那一次的 C1 用另一個站碼，轉成站 id 後是同一站
LOOP, LOOP_END = "C1", "C1*"
LOOP_KM = 22.1           # 官方全長

# 寫法見 tdx.build_topology
SEGMENTS = [
    ("red", "紅線", ["#FF6B7A", "#D7004B"], ["R3", "RK1"]),
    ("orange", "橘線", ["#FFB057", "#E07B00"], ["O1", "OT1"]),
    ("lrt", "環狀輕軌", ["#86D98A", "#3E9B3E"], ["C1", LOOP_END]),
]
ROUTES = {"R": ("紅線", ["red"]), "O": ("橘線", ["orange"]), "C": ("環狀輕軌", ["lrt"])}
# 紅線、橘線分四種日別；「假日前一天」TDX 標的就是星期五。service_days：1～7＝星期，8＝國定假日
METRO_DAYS = {
    "平日": ("weekday", {"service_days": [1, 2, 3, 4]}), "假日前一天": ("weekday", {"service_days": [5]}),
    "假日": ("holiday", {"service_days": [6, 8]}), "周日": ("holiday", {"service_days": [7]}),
}


def close_loop(lines, timetable):
    """環狀線攤成 C1 → … → C37 → C1*"""
    stations = lines[0]["Stations"]
    for s in stations:
        s["StationName"]["Zh_tw"] = s["StationName"]["Zh_tw"].removesuffix("站")
    stations.append({**stations[0], "StationID": LOOP_END, "CumulativeDistance": LOOP_KM})
    for x in timetable:
        if x["Direction"] == 0:                              # 站碼遞增
            x["DestinationStaionID"] = LOOP_END
        elif x["StationID"] == LOOP:
            x["StationID"] = LOOP_END


def main():
    if "--offline" not in sys.argv:
        tdx.download("KRTC", RAW, DATASETS)
        time.sleep(8)
        tdx.download("KLRT", RAW, DATASETS, "raw_KLRT_")
    lrt_lines, lrt_times, metro_times = load("StationOfLine", "KLRT_"), load("StationTimeTable", "KLRT_"), load("StationTimeTable")
    close_loop(lrt_lines, lrt_times)
    stations = load("Station") + load("Station", "KLRT_")
    stations.append({**next(s for s in stations if s["StationID"] == LOOP), "StationID": LOOP_END})
    segments, ids, codes_of = tdx.build_topology(load("StationOfLine") + lrt_lines, stations, SEGMENTS)

    # 到站、發車時刻都相同，站間行駛時間又只精確到分：由相鄰兩站的時刻差取平均，再扣掉停車時間
    runs = {}
    for (a, b), m in tdx.measured_runs(metro_times + lrt_times, ROUTES, codes_of, mean).items():
        runs[a, b] = runs[b, a] = max(m - tdx.DWELL, 0.5)
    print("站間行駛（分）：", {f"{a}–{b}": round(m, 1) for (a, b), m in runs.items()})
    for x in metro_times + lrt_times:
        for t in x["Timetables"]:
            if t["ArrivalTime"] == t["DepartureTime"]:
                t["ArrivalTime"] = None
    dwell = lambda st: tdx.DWELL
    trains = tdx.make_trains(metro_times, ROUTES, codes_of, ids, runs, dwell, METRO_DAYS)
    for day, list_ in tdx.make_trains(lrt_times, ROUTES, codes_of, ids, runs, dwell).items():
        trains[day] += list_
    tdx.write(OUT, "KRTC", segments, trains)


if __name__ == "__main__":
    main()
