# -*- coding: utf-8 -*-
"""
臺北捷運：TDX → topology.json、timetable_weekday/holiday.json
    py data/Taiwan/TRTC/script/timetable.py              # 下載並轉換
    py data/Taiwan/TRTC/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
"""
import json
import sys
from collections import defaultdict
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


def estimate(codes, runs, dwell):
    """依首末班車與班距排出預估的車 → {日別: [[(站, 到, 發), …], …]}"""
    line = ESTIMATED[0]
    ends = [x for x in load("FirstLastTimetable") if x["LineID"] == line]

    def ride(order, i, t):                       # 從第 i 站 t 分開出，一路開到底
        c = [(order[i], t, t)]
        for a, b in zip(order[i:], order[i + 1:]):
            arr = c[-1][2] + runs[a, b]
            c.append((b, arr, arr + (dwell(b) if b != order[-1] else 0)))
        return c

    out = defaultdict(list)
    for f in load("Frequency"):
        if f["LineID"] != line:
            continue
        day = tdx.DAYS[f["ServiceDay"]["ServiceTag"]][0]
        slots = [(tdx.minutes(h["StartTime"]), tdx.minutes(h["EndTime"]),
                  h["MinHeadwayMins"] if h["MinHeadwayMins"] == h["MaxHeadwayMins"] else HEADWAY[h["PeakFlag"]]) for h in f["Headways"]]
        for order in (codes, codes[::-1]):
            at = {x["StationID"]: x for x in ends if x["DestinationStaionID"] == order[-1]
                  and x["ServiceDay"]["Monday" if day == "weekday" else "Sunday"]}
            first, last = ([tdx.minutes(at[c][k]) for c in order[:-1]] for k in ("FirstTrainTime", "LastTrainTime"))
            # 首班：各站時刻比前一站早的，就是從那站開出的另一班
            out[day] += [ride(order, i, t) for i, t in enumerate(first) if i and t < first[i - 1]]
            t = first[0]
            while t < last[0]:
                out[day].append(ride(order, 0, t))
                t += next((h for a, b, h in slots if a <= t < b), HEADWAY["0"])
            # 末班：各站都用公布的時刻（會在大安等其他線的末班車）
            c = [(order[0], last[0], last[0])]
            for a, b, t in zip(order, order[1:], last[1:]):
                c.append((b, min(t, c[-1][2] + runs[a, b]), t))
            end = last[-1] + runs[order[-2], order[-1]]
            out[day].append(c + [(order[-1], end, end)])
    return out


def main():
    if "--offline" not in sys.argv:
        tdx.download("TRTC", RAW, ("StationOfLine", "Station", "StationTimeTable", "S2STravelTime", "FirstLastTimetable", "Frequency"))
    segments, ids, codes_of = tdx.build_topology(load("StationOfLine"), load("Station"), SEGMENTS)
    runs, dwell = tdx.travel_times(load("S2STravelTime"), NEW_RUNS)
    trains = tdx.make_trains(load("StationTimeTable"), ROUTES, codes_of, ids, runs, dwell)
    _, seg, kind = ESTIMATED
    for day, list_ in estimate(codes_of[seg], runs, dwell).items():
        for c in list_:
            trains[day].append((c[0][2], kind, ESTIMATED[0], None, [tdx.segment(seg, [(ids[st], a, d) for st, a, d in c])]))
        print(f"{day} {kind}：{len(list_)} 班")
    tdx.write(OUT, "TRTC", segments, trains)


if __name__ == "__main__":
    main()
