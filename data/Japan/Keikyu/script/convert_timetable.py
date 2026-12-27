#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json（PDF 的每一欄）→ 「車次為中心」格式

- 往返羽田空港線與横須賀方面的車要在京急蒲田折返，時刻表把它拆在上り、下り兩頁（「以下 n ページ」「n ページから」）
  → 以同一天、京急蒲田的到發時刻相同者接回同一班車。
- 同車次在某站換車種（特急 → 快特）者以 coupled_with 標為直通。同車次、同車種但分成兩欄的（神奈川新町、金沢文庫止まり）
  行先與車廂數都不同，要換車，不標。
- 直通都営浅草線的車附上都営區間（is_other），時刻取自 data/Japan/Toei（同車次、同時刻到發泉岳寺）；
  押上以遠的京成、北総等也沿用都営班表裡已接好的他社區間。
- 途中車站的增解結（後 4 両…）不處理。
"""
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
TOEI = Path(__file__).resolve().parents[2] / "Toei" / "json"
KAMATA, SENGAKUJI = "京急蒲田", "泉岳寺"
DAY_START = 180        # 3:00 前的時刻算前一天的深夜


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def minutes(v):
    t = int(v[:-2]) * 60 + int(v[-2:])
    return t + 1440 if t < DAY_START else t


def number(no):
    return int(re.match(r"\d+", no).group())


def to_leg(col):
    """一欄 → {no, type, dir, stops: [[站, 到, 發, 是否停車]], mark}"""
    stops = []
    for st, m, v in col["t"]:
        if v in ("‖", "―"):
            continue
        name = unicodedata.normalize("NFKC", st).replace("屛", "屏")
        t = None if v == "レ" else minutes(v)
        if stops and stops[-1][0] == name:              # 着・発成對的站
            if t is not None:
                stops[-1][2] = t
                stops[-1][3] = True
        else:
            stops.append([name, t, t, t is not None])
    if "ウィング" in col["type"]:            # 「全車指定席」的圖示蓋住了京急東神奈川的 レ
        i = next((i for i, (a, b) in enumerate(zip(stops, stops[1:])) if (a[0], b[0]) == ("神奈川新町", "神奈川")), None)
        if i is not None:
            stops.insert(i + 1, ["京急東神奈川", None, None, False])
    while stops and not stops[-1][3]:
        stops.pop()
    while stops and not stops[0][3]:
        stops.pop(0)
    no = col["no"] if col["no"] != "↓" else col["no_toei"]
    through = "↓" in (col["no"], col["no_toei"])
    kind = col["type"]
    if kind == "ウィング":
        kind = "モーニング・ウィング号" if col["dir"] == "up" else "イブニング・ウィング号"
    return {"no": no, "through": through, "type": kind or "普通", "dir": col["dir"],
            "stops": stops, "mark": col["mark"], "page": col["page"], "dest": col["dest"]}


def join_at_kamata(legs):
    """把拆在上り、下り兩頁的車接回一班"""
    ends = defaultdict(list)
    for leg in legs:
        if leg["mark"] == "以下":
            assert leg["stops"][-1][0] == KAMATA, leg
            ends[tuple(leg["stops"][-1][1:3])].append(leg)
    out, used, missing = [], set(), []
    for leg in legs:
        if leg["mark"] != "から":
            continue
        assert leg["stops"][0][0] == KAMATA, leg
        cand = [x for x in ends[tuple(leg["stops"][0][1:3])] if id(x) not in used and x["dir"] != leg["dir"] and x["type"] == leg["type"]
                and x["stops"][-2][0] != leg["stops"][1][0]]        # 不會開回來的方向
        if len(cand) > 1:                   # 同時有兩班 → 上り、下り的車次只差 1
            cand = [x for x in cand if abs(number(x["no"]) - number(leg["no"])) == 1]
        if len(cand) != 1:
            missing.append((leg["page"], leg["no"], leg["stops"][0], [(x["page"], x["no"]) for x in cand]))
            if not cand:
                continue
        a = cand[0]
        used.add(id(a))
        used.add(id(leg))
        out.append({**a, "stops": a["stops"] + leg["stops"][1:], "mark": "", "dest": leg["dest"], "no2": leg["no"]})
    rest = [x for x in legs if id(x) not in used]
    left = [(x["page"], x["no"], x["mark"], x["stops"][0], x["stops"][-1]) for x in rest if x["mark"]]
    print(f"  京急蒲田折返：接上 {len(out)} 班；候選不唯一或找不到 {missing}；剩下沒接的 {left}")
    return out + rest


class Router:
    def __init__(self, topo):
        self.segs = {seg["id"]: {s["name"]: (i, s["id"]) for i, s in enumerate(seg["stations"])} for seg in topo["segments"]}

    def split(self, stops):
        """逐站的序列（含通過站）→ segments。時刻表列出每一站，所以相鄰兩筆在線上也必須相鄰"""
        parts = []
        for a, b in zip(stops, stops[1:]):
            seg = next((s for s, m in self.segs.items() if a[0] in m and b[0] in m and abs(m[a[0]][0] - m[b[0]][0]) == 1), None)
            if seg is None:
                raise SystemExit(f"{a} → {b} 不相鄰：{stops}")
            step = self.segs[seg][b[0]][0] - self.segs[seg][a[0]][0]
            if parts and parts[-1][:2] == [seg, step]:
                parts[-1][2].append(b)
            else:
                parts.append([seg, step, [a, b]])
        return [{"id": seg, "s": [self.segs[seg][x[0]][1] for x in part], "t": [t for x in part for t in x[1:3]],
                 "v": [1 if x[3] else 2 for x in part]} for seg, _, part in parts]


def fill_passes(stops, km):
    """通過站的時刻依里程內插"""
    dist = [0.0]
    for a, b in zip(stops, stops[1:]):
        dist.append(dist[-1] + km[frozenset((a[0], b[0]))])
    known = [i for i, s in enumerate(stops) if s[3]]
    for i, j in zip(known, known[1:]):
        for k in range(i + 1, j):
            t = stops[i][2] + (stops[j][1] - stops[i][2]) * (dist[k] - dist[i]) / (dist[j] - dist[i])
            stops[k][1] = stops[k][2] = round(t, 1)


def toei_segments(day):
    """都営浅草線的車：(車次, "in"/"out") → [(停靠, 押上以遠的他社段)]（泉岳寺在尾／在頭）。都営的車次有時加 a、b（同號的不同車）"""
    names = {s["id"]: s["name"] for seg in load(TOEI / "topology.json")["segments"] for s in seg["stations"]}
    out = defaultdict(list)
    for tr in load(TOEI / "timetable" / f"timetable_{day}.json"):
        for i, seg in enumerate(tr["segments"]):
            if seg["id"] != "asakusa":
                continue
            stops = [(names[s], seg["t"][2 * i], seg["t"][2 * i + 1]) for i, s in enumerate(seg["s"]) if seg["v"][i] != 2]
            far = [{**x, "s": [names.get(s, s) for s in x["s"]]} for x in tr["segments"]]
            no = tr["no"].split("|")[0].rstrip("ab")
            if stops[-1][0] == SENGAKUJI:
                out[no, "in"].append((stops, far[:i]))
            if stops[0][0] == SENGAKUJI:
                out[no, "out"].append((stops, far[i + 1:]))
    return out


def main():
    topo = load(JSON_DIR / "topology.json")
    router = Router(topo)
    km = {frozenset((a["name"], b["name"])): b["km"] - a["km"] for seg in topo["segments"] for a, b in zip(seg["stations"], seg["stations"][1:])}
    sid = {s["name"]: s["id"] for seg in topo["segments"] for s in seg["stations"]}
    raw = load(RAW_DIR / "raw_timetable.json")
    for day in ("weekday", "holiday"):
        print(day)
        legs = join_at_kamata([to_leg(c) for c in raw if c["day"] == day])
        toei, through, beyond = toei_segments(day), Counter(), Counter()
        count = Counter(x["no"] for x in legs)
        trains, by_no = [], defaultdict(list)
        for leg in legs:
            stops = leg["stops"]
            fill_passes(stops, km)
            first = stops[0]
            no = leg["no"] if count[leg["no"]] == 1 else f"{leg['no']}|{sid[first[0]]}_{first[2]}"
            tr = {"no": no, "type": leg["type"], "segments": router.split(stops)}
            tr["segments"][0]["v"][0] = 0
            tr["segments"][-1]["v"][-1] = 3
            # 都営直通
            for end, key in ((stops[0], "in"), (stops[-1], "out")):
                if end[0] != SENGAKUJI or not leg["through"]:
                    continue
                # 京急的 836SH 在都営是 836H；泉岳寺的到、發分別記在兩家，差的是停車時間
                hit = [(s, far) for s, far in toei[leg["no"].replace("SH", "H"), key]
                       if 0 <= (end[1] - s[-1][1] if key == "in" else s[0][2] - end[2]) <= 6]
                through[key, len(hit)] += 1
                if len(hit) == 1:
                    s, far = hit[0]
                    seg = {"id": "toei_asakusa", "s": [sid.get(n, n) if n == SENGAKUJI else n for n, *_ in s],
                           "t": [t for _, a, d in s for t in (a, d)], "v": [1] * len(s),
                           "is_other": True, "system_name": "都営交通", "system_path": "data/Japan/Toei/"}
                    tr["segments"] = far + [seg] + tr["segments"] if key == "in" else tr["segments"] + [seg] + far
                    beyond.update(x["system_name"] for x in far)
            trains.append(tr)
            by_no[leg["no"]].append((leg, tr))
        # 同車次、前一段的終點就是下一段的起點 → 直通（換車種）
        linked = Counter()
        for no, items in by_no.items():
            for a, ta in items:
                for b, tb in items:
                    if a is not b and a["type"] != b["type"] and a["stops"][-1][0] == b["stops"][0][0] and 0 <= b["stops"][0][2] - a["stops"][-1][1] <= 15:
                        at = sid[b["stops"][0][0]]
                        ta.setdefault("coupled_with", []).append({"train_id": tb["no"], "station_id": at, "action": "direct"})
                        tb.setdefault("coupled_with", []).append({"train_id": ta["no"], "station_id": at, "action": "direct"})
                        linked[f"{a['type']}→{b['type']} {a['stops'][-1][0]}"] += 1
        assert len({t["no"] for t in trains}) == len(trains), [n for n, c in Counter(t["no"] for t in trains).items() if c > 1][:5]
        trains.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(trains, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"  {len(trains)} 班", dict(Counter(t["type"] for t in trains)))
        print("  直通", dict(through), "押上以遠", dict(beyond), "換車種", dict(linked))
if __name__ == "__main__":
    main()
