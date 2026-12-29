# -*- coding: utf-8 -*-
"""
臺北捷運：TDX → topology.json、timetable_weekday/holiday.json
    py data/Taiwan/TRTC/script/timetable.py              # 下載並轉換
    py data/Taiwan/TRTC/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
"""
import json
import sys
from collections import Counter, defaultdict
from math import cos, hypot, radians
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
# 紅線週六、週日不同，其餘路線整個假日同一份
DAYS = {"平日": ("weekday", None), "假日": ("holiday", None), "週六": ("holiday", "saturday"), "週日": ("holiday", "holiday")}
# S2STravelTime（2020 年）還沒有的區間：依時刻表相鄰兩站的發車差推得，分鐘
NEW_RUNS = {("R01", "R02"): 2.2}
DWELL = 25 / 60


def build_topology():
    """→ 路段清單、站碼 → 站 id。同名的轉乘站（台北車站 R10／BL12）合併成同一個 id，用先出現的站碼"""
    pos = {s["StationID"]: (s["StationPosition"]["PositionLon"], s["StationPosition"]["PositionLat"]) for s in load("Station")}
    lines = {x["LineID"]: {s["StationID"]: (s["StationName"]["Zh_tw"], s["CumulativeDistance"]) for s in x["Stations"]} for x in load("StationOfLine")}
    straight = lambda a, b: hypot((pos[a][0] - pos[b][0]) * cos(radians(25)) * 111.32, (pos[a][1] - pos[b][1]) * 110.57)
    ids, by_name, segments, codes_of = {}, {}, [], {}
    for sid, name, color, ends in SEGMENTS:
        line = lines["".join(c for c in ends[0][:2] if c.isalpha())]
        order = list(line)
        if len(ends) == 2 and ends[1][-1].isalpha():
            codes = ends
        else:                                    # 支線：分岔站＋其後連號的站
            codes = ends[:-2] + order[order.index(ends[-2]):order.index(ends[-1]) + 1]
        stations, km = [], 0
        for i, c in enumerate(codes):
            if i:
                a = codes[i - 1]
                gap = line[c][1] - line[a][1] if not c[-1].isalpha() else line[c][1]
                if gap < straight(a, c) / 2:       # 廣慈／奉天宮的累計里程是錯的（到象山只有 0.1 km）
                    print(f"   里程改用直線距離：{line[a][0]}–{line[c][0]} {gap:.2f} → {straight(a, c) * 1.05:.2f} km")
                    gap = straight(a, c) * 1.05
                km += gap
            ids[c] = by_name.setdefault(line[c][0], c)
            stations.append({"id": ids[c], "name": line[c][0], "km": round(km, 2)})
        codes_of[sid] = codes
        segments.append({"id": sid, "name": name, "map_color": color, "stations": stations})
    return segments, ids, codes_of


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
        day = DAYS[f["ServiceDay"]["ServiceTag"]][0]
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
    segments, ids, codes_of = build_topology()
    (OUT / "topology.json").write_text(json.dumps({"operator_id": "TRTC", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")

    runs, dwells = {}, {}
    for (a, b), m in NEW_RUNS.items():
        runs[a, b] = runs[b, a] = m
    for x in load("S2STravelTime"):              # 只有單方向，反方向視為相同
        for t in x["TravelTimes"]:
            a, b = t["FromStationID"], t["ToStationID"]
            runs[a, b] = runs[b, a] = t["RunTime"] / 60
            if t["StopTime"]:
                dwells[a] = t["StopTime"] / 60
    dwell = lambda st: dwells.get(st, DWELL)

    groups, total, skipped = defaultdict(lambda: defaultdict(dict)), Counter(), Counter()
    for x in load("StationTimeTable"):
        tag = x["ServiceDay"]["ServiceTag"]
        if x["RouteID"] not in ROUTES:
            sys.exit(f"❌ 沒見過的營運路線 {x['RouteID']}，請加進 ROUTES")
        if x["StationID"] == x["DestinationStaionID"]:       # 終點站的「發車」是折返或進廠
            skipped[tag] += len(x["Timetables"])
            continue
        for t in x["Timetables"]:
            groups[tag, x["RouteID"], x["DestinationStaionID"]][x["StationID"]][tdx.minutes(t["DepartureTime"])] = None
        total[tag] += len(x["Timetables"])

    trains, used, seq = defaultdict(list), Counter(), Counter()
    for (tag, route, dest), deps in sorted(groups.items()):
        kind, segs = ROUTES[route]
        codes = codes_of[segs[0]]
        if len(segs) > 1:
            codes = codes[:codes.index(codes_of[segs[1]][0])] + codes_of[segs[1]]
        if codes.index(dest) < max(codes.index(s) for s in deps):
            codes = codes[::-1]
        stops = [s for s in codes if s in deps]
        i = codes.index(stops[0])
        if stops + [dest] != codes[i:i + len(stops) + 1]:
            print(f"   ⚠️ {tag} {route} 往{dest}：中間有站沒有時刻 {stops}")
        def run(a, b):
            i, j = codes.index(a), codes.index(b)
            return sum(runs[codes[n], codes[n + 1]] for n in range(i, j)) + sum(dwell(c) for c in codes[i + 1:j])
        got = tdx.chain(stops, deps, dest, run, f"{tag} {kind} 往{dest}", dwell, 2, 3)
        used[tag] += sum(len(c) - (c[-1][0] == dest) for c in got)
        print(f"{tag} {route} 往 {dest}：{len(got)} 班，起站 {dict(Counter(c[0][0] for c in got))}")
        day, day_kind = DAYS[tag]
        for c in got:
            parts = []                           # 跨路段的車在分岔站切開
            for s in segs if codes[0] == codes_of[segs[0]][0] else segs[::-1]:
                p = [(ids[st], a, d) for st, a, d in c if st in codes_of[s]]
                if len(p) > 1:
                    parts.append({"id": s, "s": [st for st, _, _ in p], "t": [round(t, 2) for _, a, d in p for t in (a, d)],
                                  "v": [0] + [1] * (len(p) - 2) + [3]})
            trains[day].append((c[0][2], kind, route[0], day_kind, parts))

    _, seg, kind = ESTIMATED
    for day, list_ in estimate(codes_of[seg], runs, dwell).items():
        for c in list_:
            trains[day].append((c[0][2], kind, ESTIMATED[0], None, [{"id": seg, "s": [ids[st] for st, _, _ in c],
                                "t": [round(t, 2) for _, a, d in c for t in (a, d)], "v": [0] + [1] * (len(c) - 2) + [3]}]))
        print(f"{day} {kind}：{len(list_)} 班")

    for tag in total:
        print(f"{'✅' if total[tag] == used[tag] else '❌'} {tag}：原始 {total[tag]} 筆發車，串進列車 {used[tag]} 筆（另略過終點站 {skipped[tag]} 筆）")
    for day, list_ in trains.items():
        out = []
        for _, kind, line, day_kind, parts in sorted(list_, key=lambda x: x[0]):
            seq[day, line] += 1                  # 沒有公開車次：自編號，只當主鍵（show_train_id: false）
            out.append({"no": f"{line}{seq[day, line]:04d}", "type": kind, **({"day_kind": day_kind} if day_kind else {}), "segments": parts})
        path = OUT / "timetable" / f"timetable_{day}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in out) + "\n]\n", encoding="utf-8")
        print(f"✅ {path.name}：{len(out)} 班")


if __name__ == "__main__":
    main()
