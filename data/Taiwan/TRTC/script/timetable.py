# -*- coding: utf-8 -*-
"""
臺北捷運：TDX → topology.json、timetable_weekday/holiday.json
    py data/Taiwan/TRTC/script/timetable.py              # 下載並轉換
    py data/Taiwan/TRTC/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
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

# 路段：id、名稱、路網圖線色 [深色, 淺色]、起站、迄站（TDX 的站碼順序；支線從分岔站開始）
SEGMENTS = [
    ("tamsui_xinyi", "淡水信義線", ["#FF6B7A", "#D90023"], ["R01", "R28"]),
    ("xinbeitou", "新北投支線", ["#FFA9B6", "#E0607A"], ["R22", "R22A"]),
    ("songshan_xindian", "松山新店線", ["#3DBE8B", "#008659"], ["G01", "G19"]),
    ("xiaobitan", "小碧潭支線", ["#DDE84A", "#9AA600"], ["G03", "G03A"]),
    ("zhonghe_xinlu", "中和新蘆線", ["#FFC94D", "#E09A00"], ["O01", "O21"]),
    ("luzhou", "中和新蘆線（蘆洲）", ["#FFC94D", "#E09A00"], ["O12", "O50", "O54"]),
    ("bannan", "板南線", ["#4DA3FF", "#0070BD"], ["BL01", "BL23"]),
    ("wenhu", "文湖線", ["#D9A55A", "#A8752A"], ["BR01", "BR24"]),
]
# TDX 的營運路線 → (車種, 依序經過的路段)
ROUTES = {
    "R-1": ("淡水信義線", ["tamsui_xinyi"]), "R-2": ("淡水信義線", ["tamsui_xinyi"]), "R-3": ("新北投支線", ["xinbeitou"]),
    "G-1": ("松山新店線", ["songshan_xindian"]), "G-2": ("松山新店線", ["songshan_xindian"]), "G-3": ("小碧潭支線", ["xiaobitan"]),
    "O-1": ("中和新蘆線", ["zhonghe_xinlu"]), "O-2": ("中和新蘆線", ["zhonghe_xinlu", "luzhou"]),
    "BL-1": ("板南線", ["bannan"]), "BL-2": ("板南線", ["bannan"]),
}
# 文湖線機動發車、沒有時刻表：依班距排出預估的車，只給轉乘查詢與等時圈用（沒有運行圖視圖），車種名稱標明是預估。
# 官方班距只有範圍（尖峰 2～4、離峰 4～10 分）；離峰取 5 分，2026-12-29（二）21 時由即時資料 LiveBoard 量到 3.7～4.5 分
ESTIMATED = ("BR", "wenhu", "文湖線（預估）")
HEADWAY = {"1": 3, "0": 5}
# S2STravelTime（2020 年）還沒有的區間：依時刻表相鄰兩站的發車差推得，分鐘
NEW_RUNS = {("R01", "R02"): 2.2}


def main():
    if "--offline" not in sys.argv:
        tdx.download("TRTC", RAW, ("StationOfLine", "Station", "StationTimeTable", "S2STravelTime", "FirstLastTimetable", "Frequency"))
    segments, ids, codes_of = tdx.build_topology(load("StationOfLine"), load("Station"), SEGMENTS)
    runs, dwell = tdx.travel_times(load("S2STravelTime"), NEW_RUNS)
    trains = tdx.make_trains(load("StationTimeTable"), ROUTES, codes_of, ids, runs, dwell)
    _, seg, kind = ESTIMATED
    guess = tdx.estimate(codes_of[seg], runs, dwell, ESTIMATED[0], load("Frequency"), load("FirstLastTimetable"), HEADWAY)
    for day, list_ in guess.items():
        for c in list_:
            trains[day].append((c[0][2], kind, ESTIMATED[0], {}, [tdx.segment(seg, [(ids[st], a, d) for st, a, d in c])]))
        print(f"{day} {kind}：{len(list_)} 班")
    tdx.write(OUT, "TRTC", segments, trains)


if __name__ == "__main__":
    main()
