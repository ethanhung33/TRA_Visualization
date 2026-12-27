#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — ODPT TrainTimetable → 「車次為中心」格式

- 直通他社的車在 ODPT 只有都営區間的時刻。押上、泉岳寺、目黒、新宿 以遠取自 data/Japan/{Keisei,Keikyu,Tokyu,Keio} 的成品班表
  （同番号、同時刻到發邊界站），記成 is_other 段；那四家重爬後要重跑本程式。
- 不同路線會用到相同番号（973K 同時在浅草線與新宿線）→ 重複者加「|線」後綴，前端只顯示 | 之前。
- 都電的番号是 ODPT 自編（ODPT0059），不是真的列車番号 → 讓「|」之前留空，畫面不顯示。
- 都電週六與假日班表不同 → 都放在 timetable_holiday.json，以 day_kind 區分（core.js 依日期篩選）。
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from interpolate_passes import PassInterpolator   # noqa: E402


try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
SEGS = {"Asakusa": ["asakusa"], "Mita": ["mita"], "Shinjuku": ["shinjuku"], "Oedo": ["oedo_east", "oedo_main"],
        "Arakawa": ["arakawa"], "NipporiToneri": ["nippori_toneri"]}
FILES = {"Weekday": ("weekday", None), "SaturdayHoliday": ("holiday", None),
         "Saturday": ("holiday", "saturday"), "Holiday": ("holiday", "holiday")}
DAY_START = 180        # 3:00 前的時刻算前一天的深夜


JAPAN = Path(__file__).resolve().parents[2]
BORDERS = {("asakusa", "押上"): "Keisei", ("asakusa", "泉岳寺"): "Keikyu", ("mita", "目黒"): "Tokyu",
           ("shinjuku", "新宿"): "Keio"}


class Through:
    """都営直通車在他社的停靠站，取自那家公司的成品班表。"""

    def __init__(self, system, border, day):
        base = JAPAN / system / "json"
        self.border, self.index = border, defaultdict(list)
        path = base / "timetable" / f"timetable_{day}.json"
        if not path.exists():
            return
        topo = json.loads((base / "topology.json").read_text(encoding="utf-8"))
        self.names = {st["id"]: st["name"] for seg in topo["segments"] for st in seg["stations"]}
        self.company = json.loads((base / "setting.json").read_text(encoding="utf-8"))["system_name"]
        self.path = f"data/Japan/{system}/"
        self.trains = {t["no"]: t for t in json.loads(path.read_text(encoding="utf-8"))}
        for t in self.trains.values():
            parts = self.parts(t)
            toei = [i for i, p in enumerate(parts) if p[0] == "都営交通"]
            own = [i for i, p in enumerate(parts) if p[0] == self.company]
            if not toei or not own:
                continue
            # out＝從都営開進他社：邊界站在他社區間的頭
            way = "out" if toei[0] < own[0] else "in"
            far = parts[own[0]:] if way == "out" else parts[:own[-1] + 1]
            mine = parts[own[0] - 1][2] if way == "out" else parts[own[-1] + 1][2]            # 都営那一側記的停靠站
            near, end = (mine[-1], mine[0]) if way == "out" else (mine[0], mine[-1])          # 邊界站、都営的另一端
            assert near[0] == border, (system, t["no"], near)
            item = (near, self.follow(t, far, way))
            self.index[self.number(t["no"]), way].append(item)
            self.index[(end[0], end[2] if way == "out" else end[1]), way].append(item)

    @staticmethod
    def number(no):
        """都営有時加 a、b（同號的不同車），京急多一個 S（836SH＝836H）"""
        return no.split("|")[0].rstrip("ab").replace("SH", "H")

    def parts(self, t):
        """一班車 → [[公司, 路徑, [(站名, 到, 發)]]]：只留停靠站，同公司的相鄰段合併"""
        out = []
        for seg in t["segments"]:
            other = seg.get("is_other")
            key = [seg["system_name"], seg.get("system_path")] if other else [self.company, self.path]
            stops = [(self.names.get(x, x), seg["t"][2 * i], seg["t"][2 * i + 1])
                     for i, x in enumerate(seg["s"]) if seg["v"][i] != 2]
            self.add(out, key, stops)
        return out

    @staticmethod
    def add(out, key, stops):
        if out and out[-1][:2] == key:
            out[-1][2].extend(stops[1:] if stops and out[-1][2][-1][0] == stops[0][0] else stops)
        elif stops:
            out.append([*key, list(stops)])

    def follow(self, t, far, way):
        """途中換番号或種別的車（coupled_with direct）接著走完"""
        far, seen = [[a, b, list(c)] for a, b, c in far], {t["no"]}
        while True:
            edge = far[-1][2][-1] if way == "out" else far[0][2][0]
            nxt = None
            for c in t.get("coupled_with", ()):
                x = self.trains.get(c["train_id"])
                if x is None or c["action"] != "direct" or x["no"] in seen or self.names[c["station_id"]] != edge[0]:
                    continue
                parts = self.parts(x)
                if (parts[0][2][0] if way == "out" else parts[-1][2][-1])[0] == edge[0]:
                    nxt = x, parts
            if nxt is None:
                return far
            t, parts = nxt
            seen.add(t["no"])
            out = []
            for a, b, c in (far + parts if way == "out" else parts + far):
                self.add(out, [a, b], c)
            far = out

    def attach(self, train, way, end):
        """end＝(都営另一端的站名, 時刻)：兩家番号不同的車（京王 5801＝都営 505T）改以兩端的站與時刻對應。

        把他社區間接到 train 的頭或尾，邊界站的到發時刻兩邊一致。→ 有沒有對到"""
        own = train["segments"][-1 if way == "out" else 0]
        arr, dep = own["t"][-2:] if way == "out" else own["t"][:2]
        for key in (self.number(train["no"]), end):
            hit = [far for near, far in self.index[key, way]
                   if abs((near[1] - arr) if way == "out" else (near[2] - dep)) <= 1]
            if hit:
                break
        if len(hit) != 1:
            return len(hit)
        far = hit[0]
        edge = far[0][2][0] if way == "out" else far[-1][2][-1]
        assert edge[0] == self.border, (train["no"], edge)
        if way == "out":
            dep = max(arr, edge[2])
            own["t"][-1] = dep
            far[0][2][0] = (edge[0], arr, dep)
            sid = own["s"][-1]
        else:
            arr = min(dep, edge[1])
            own["t"][0] = arr
            far[-1][2][-1] = (edge[0], arr, dep)
            sid = own["s"][0]
        segs = []
        for name, path, stops in far:
            seg = {"id": f"other_{name}", "s": [sid if n == self.border else n for n, _, _ in stops],
                   "t": [x for _, a, d in stops for x in (a, d)], "v": [0] + [1] * (len(stops) - 2) + [3],
                   "is_other": True, "system_name": name}
            if path:
                seg["system_path"] = path
            segs.append(seg)
        train["segments"][len(train["segments"]) if way == "out" else 0:0 if way == "in" else None] = segs
        return 1


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def minute(text):
    h, m = map(int, text.split(":"))
    v = h * 60 + m
    return v + 1440 if v < DAY_START else v


def main():
    topo, meta = load(JSON_DIR / "topology.json"), load(RAW_DIR / "raw_railway.json")
    seg_ids = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in topo["segments"]}
    names = {s["owl:sameAs"]: s["dc:title"].replace("ヶ", "ケ") for s in meta["stations"]}
    kinds = {t["owl:sameAs"]: t["dc:title"].replace("普通", "各駅停車") for t in meta["types"]}
    ip = PassInterpolator(topo)
    out, stats = {"weekday": [], "holiday": []}, Counter()
    links, through = {}, Counter()        # through：(日, 邊界站, 方向, 對到幾班)
    for t in load(RAW_DIR / "raw_timetable.json"):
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
        ends = [("out", train["segments"][-1], -1), ("in", train["segments"][0], 0)]
        for way, seg, k in ends:
            name = next((n for n, i in seg_ids[seg["id"]].items() if i == seg["s"][k]), None)
            system = BORDERS.get((seg["id"], name))
            if system:
                end = (stops[0][0], stops[0][2]) if way == "out" else (stops[-1][0], stops[-1][1])
                if (system, day) not in links:
                    links[system, day] = Through(system, name, day)
                through[day, name, way, links[system, day].attach(train, way, end)] += 1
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
        print("  直通", {" ".join(map(str, k[1:])): n for k, n in sorted(through.items()) if k[0] == day})
        print(day, len(trains), {k[1]: n for k, n in stats.items() if k[0] == day}, dict(Counter(t["type"] for t in trains)))


if __name__ == "__main__":
    main()
