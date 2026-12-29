# -*- coding: utf-8 -*-
"""
新北捷運（環狀線、三鶯線、淡海輕軌、安坑輕軌）：TDX → topology.json、timetable_weekday/holiday.json
    py data/Taiwan/NTMC/script/timetable.py              # 下載並轉換
    py data/Taiwan/NTMC/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
"""
import json
import sys
import time
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[4]
SYS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tdx

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = SYS / "raw", SYS / "json"
# 環狀線、三鶯線在 TDX 是 NTMC，兩條輕軌是 NTRT（沒有 S2STravelTime）
load = lambda name, op="": json.loads((RAW / f"raw_{op}{name}.json").read_text(encoding="utf-8"))
both = lambda name: load(name) + load(name, "NTRT_")

# 寫法見 tdx.build_topology
SEGMENTS = [
    ("circular", "環狀線", ["#FFE04A", "#C2A000"], ["Y07", "Y20"]),
    ("sanying", "三鶯線", ["#79BCE8", "#2F86C1"], ["LB01", "LB12"]),
    ("danhai", "淡海輕軌", ["#7BC67E", "#3E8E41"], ["V01", "V11"]),
    ("lanhai", "淡海輕軌（藍海線）", ["#8FA8FF", "#3D5BD9"], ["V09", "V28", "V27", "V26"]),
    ("ankeng", "安坑輕軌", ["#D9A98C", "#9C5A33"], ["K01", "K09"]),
]
ROUTES = {
    "Y-1": ("環狀線", ["circular"]), "LB": ("三鶯線", ["sanying"]),
    "V-1": ("淡海輕軌綠山線", ["danhai"]), "V-2": ("淡海輕軌藍海線", ["danhai", "lanhai"]),
    "K-1": ("安坑輕軌", ["ankeng"]), "K-2": ("安坑輕軌", ["ankeng"]),
}


def drop_after_last(timetable, last_trains):
    """剔除比官方末班車還晚的時刻（環狀線假日有幾站混進別的版本，板橋末班 00:11 卻列到 00:46）"""
    last = {}
    for x in last_trains:
        key = x["StationID"], x["DestinationStaionID"]
        last[key] = max(last.get(key, 0), tdx.minutes(x["LastTrainTime"]))
    for x in timetable:
        limit = last.get((x["StationID"], x["DestinationStaionID"]))
        late = [t["DepartureTime"] for t in x["Timetables"] if limit and tdx.minutes(t["DepartureTime"]) > limit + 1]
        if late:
            print(f"   ✂️ {x['ServiceDay']['ServiceTag']} {x['StationName']['Zh_tw']} 往{x['DestinationStationName']['Zh_tw']}：剔除末班車之後的 {'、'.join(late)}")
            x["Timetables"] = [t for t in x["Timetables"] if t["DepartureTime"] not in late]
    return timetable


def main():
    if "--offline" not in sys.argv:
        tdx.download("NTMC", RAW, ("StationOfLine", "Station", "StationTimeTable", "S2STravelTime", "FirstLastTimetable"))
        time.sleep(5)
        tdx.download("NTRT", RAW, ("StationOfLine", "Station", "StationTimeTable"), "raw_NTRT_")
    segments, ids, codes_of = tdx.build_topology(both("StationOfLine"), both("Station"), SEGMENTS)
    lrt = tdx.measured_runs(load("StationTimeTable", "NTRT_"), ROUTES, codes_of, median)
    print("輕軌站間行駛（分）：", {"–".join(sorted(k)): v for k, v in sorted(lrt.items(), key=lambda x: sorted(x[0]))})
    runs, dwell = tdx.travel_times(load("S2STravelTime"), lrt)
    trains = tdx.make_trains(drop_after_last(both("StationTimeTable"), load("FirstLastTimetable")), ROUTES, codes_of, ids, runs, dwell)
    tdx.write(OUT, "NTMC", segments, trains)


if __name__ == "__main__":
    main()
