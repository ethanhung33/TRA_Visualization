# -*- coding: utf-8 -*-
"""
桃園機場捷運：TDX → topology.json、timetable_weekday/holiday.json
    py data/Taiwan/TYMC/script/timetable.py              # 下載並轉換
    py data/Taiwan/TYMC/script/timetable.py --offline    # 只用 raw/ 裡的檔案重轉
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SYS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import tdx
from interpolate_passes import PassInterpolator

sys.stdout.reconfigure(encoding="utf-8")
RAW, OUT = SYS / "raw", SYS / "json"
LINE = "airport"
TYPES = {1: "普通車", 2: "直達車"}
DAYS = {"平日": "weekday", "假日": "holiday"}
load = lambda name: json.loads((RAW / f"raw_{name}.json").read_text(encoding="utf-8"))
short = lambda name: name if name == "台北車站" else name.removesuffix("站")


def main():
    if "--offline" not in sys.argv:
        tdx.download("TYMC", RAW)

    line = load("StationOfLine")[0]["Stations"]
    order = [s["StationID"] for s in line]
    topo = {"operator_id": "TYMC", "segments": [{"id": LINE, "name": "機場捷運", "stations": [
        {"id": s["StationID"], "name": short(s["StationName"]["Zh_tw"]), "km": round(s["CumulativeDistance"], 2)} for s in line]}]}
    (OUT / "topology.json").write_text(json.dumps(topo, ensure_ascii=False, indent=1), encoding="utf-8")

    runs = {(x["TrainType"], t["FromStationID"], t["ToStationID"]): t["RunTime"] / 60 for x in load("S2STravelTime") for t in x["TravelTimes"]}
    groups = defaultdict(lambda: defaultdict(dict))      # (日別, 方向, 終點, 車種, 停站模式) → 站 → {發車: 到站}
    for x in load("StationTimeTable"):
        day = DAYS[x["ServiceDay"]["ServiceTag"]]
        for t in x["Timetables"]:
            key = (day, x["Direction"], x["DestinationStaionID"], t["TrainType"], t["StoppingPatternID"])
            groups[key][x["StationID"]][tdx.minutes(t["DepartureTime"])] = tdx.minutes(t["ArrivalTime"]) if t.get("ArrivalTime") else None

    trains = defaultdict(list)
    for (day, direction, dest, kind, pattern), deps in sorted(groups.items()):
        stops = [s for s in (order if direction == 0 else order[::-1]) if s in deps]
        # 部分站沒有對應車種的行駛時間（直達車經過、但只有加班車停的）→ 用普通車的
        run = lambda a, b: runs.get((kind, a, b)) or runs[1, a, b]
        got = tdx.chain(stops, deps, dest, run, f"{day} {TYPES[kind]} 往{dest}")
        print(f"{day} {TYPES[kind]} {pattern} 往 {dest}：{len(got)} 班，起站 {dict(Counter(c[0][0] for c in got))}")
        trains[day] += [(direction, kind, c) for c in got]

    ip = PassInterpolator(topo)
    for day, list_ in trains.items():
        out, seq = [], Counter()
        for direction, kind, c in sorted(list_, key=lambda x: x[2][0][2]):
            # 沒有公開車次：自編號，只當主鍵（show_train_id: false）。往機場、環北為奇數
            seq[direction] += 1
            no = f"{'E' if kind == 2 else 'C'}{seq[direction] * 2 - (direction == 0)}"
            train = {"no": no, "type": TYPES[kind], "segments": [{"id": LINE, "s": [s for s, _, _ in c],
                     "t": [round(t, 2) for _, a, d in c for t in (a, d)], "v": [0] + [1] * (len(c) - 2) + [3]}]}
            ip.process_train(train)
            out.append(train)
        path = OUT / "timetable" / f"timetable_{day}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in out) + "\n]\n", encoding="utf-8")
        print(f"✅ {path.name}：{len(out)} 班")


if __name__ == "__main__":
    main()
