#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 東急電鉄 raw_timetable.json → 「車次為中心」格式

- 直通東京メトロ的車用 Metro 的列車番号（與 Tokyo_Metro 班表相同，跨公司合併靠它）；其餘用駅探 tx 尾端的 6 碼。
- 同一班車會在多條線各列一次（東横線＋新横浜線）→ 以各站時刻合併。
- 複々線區間（田園調布〜日吉、二子玉川〜溝の口）分到列車實際走的線。
- 拓樸外的站從東急的邊界站往外走，在公司交界處換公司，記成 is_other 段。
- 小線（池上、多摩川、世田谷、こどもの国）只有發車時刻：終點到達＝前一站發車＋抽查的行駛分鐘。
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402
from interpolate_passes import PassInterpolator   # noqa: E402
from jp_station_name import clean_station_name   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
DAY_START = 180        # 3:00 前始發的車算前一天的深夜
METRO_DIR = ROOT / "data/Japan/Tokyo_Metro/json"
LINE_SEG = {"東横線": "toyoko", "目黒線": "meguro", "新横浜線": "shin_yokohama", "田園都市線": "denentoshi",
            "大井町線": "oimachi", "池上線": "ikegami", "多摩川線": "tamagawa", "世田谷線": "setagaya",
            "こどもの国線": "kodomonokuni"}
PARALLEL = [("toyoko", "meguro"), ("denentoshi", "oimachi")]      # 並行的複々線
TYPES = {"Ｆライナー": "Fライナー", "Ｓ−ＴＲＡＩＮ": "S-TRAIN"}

METRO, TOEI, SOTETSU, MM = "東京メトロ", "都営交通", "相模鉄道", "横浜高速鉄道"
PATHS = {METRO: "data/Japan/Tokyo_Metro/", TOEI: "data/Japan/Toei/", "東武鉄道": "data/Japan/Tobu/",
         "西武鉄道": "data/Japan/Seibu/"}      # 收錄後補上其他公司
FIRST = {"目黒": METRO, "渋谷": METRO, "新横浜": SOTETSU, "横浜": MM}      # 東急邊界站 → 隔壁公司
# 在這站之後離開東京メトロ（下一站不是 Metro 的站時）；S-TRAIN 不停小竹向原，先由 add_border 補上通過點
LEAVE = {"白金高輪": TOEI, "赤羽岩淵": "埼玉高速鉄道", "押上": "東武鉄道", "和光市": "東武鉄道", "小竹向原": "西武鉄道"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Topo:
    def __init__(self):
        self.raw = load(JSON_DIR / "topology.json")
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.raw["segments"]}
        self.id = {n: i for s in self.seg.values() for n, i in s.items()}
        self.own = {clean_station_name(n): n for n in self.id}
        self.only = {s: set(names) - {n for o, x in self.seg.items() if o != s for n in x}
                     for s, names in self.seg.items()}


def outward(stops, metro_names):
    """從東急邊界站往外的停靠站（第 0 站＝邊界站）→ [(公司, 停靠站)]，交界站在兩段各記一次。"""
    op = FIRST[stops[0]["sta"]]
    out = [(op, [stops[0]])]
    for prev, s in zip(stops, stops[1:]):
        # 白金高輪 以北三田線的站與 Metro 同名（日比谷、大手町…），所以只在 Metro 內判斷
        if op == METRO and s["sta"] not in metro_names:
            op = LEAVE[prev["sta"]]
            out.append((op, [prev]))
        out[-1][1].append(s)
    return [x for x in out if len(x[1]) > 1]


def other_seg(op, stops, topo):
    seg = {"id": f"other_{op}", "s": [topo.id.get(s["sta"], s["sta"]) for s in stops],
           "t": [x for s in stops for x in (s["arr"], s["dep"])], "v": [0] + [1] * (len(stops) - 2) + [3],
           "is_other": True, "system_name": op}
    if op in PATHS:
        seg["system_path"] = PATHS[op]
    for i, s in enumerate(stops):
        if s.get("pass"):
            seg["v"][i] = 2
    return seg


def pass_times(day):
    """S-TRAIN 通過 小竹向原 的時刻，取自 Tokyo_Metro 班表（番号相同）→ {番号: 分}"""
    border = {st["id"] for s in load(METRO_DIR / "topology.json")["segments"] for st in s["stations"] if st["name"] == "小竹向原"}
    return {t["no"].split("|")[0]: g["t"][2 * i] for t in load(METRO_DIR / "timetable" / f"timetable_{day}.json")
            if t["type"] == "S-TRAIN" for g in t["segments"] for i, s in enumerate(g["s"]) if s in border}


def add_border(stops, metro_names, t):
    """不停 小竹向原 的 S-TRAIN：在 池袋（Metro）與西武的站之間插入通過點"""
    i = next(i for i in range(1, len(stops)) if "池袋" in (stops[i - 1]["sta"], stops[i]["sta"])
             and not {stops[i - 1]["sta"], stops[i]["sta"]} <= metro_names)
    assert stops[i - 1]["dep"] <= t <= stops[i]["arr"], (stops[i - 1], t, stops[i])
    stops.insert(i, {"sta": "小竹向原", "arr": t, "dep": t, "pass": True})


def own_segments(stops, lines, topo, problems):
    """東急區間的停靠站 → segments"""
    names = {s["sta"] for s in stops}
    avoid = set()
    for a, b in PARALLEL:
        sa, sb = len(names & topo.only[a]), len(names & topo.only[b])
        if a == "denentoshi" and names & topo.only["oimachi"]:       # 大井町線直通田園都市線：溝の口 才換線
            avoid.add("denentoshi")
        elif sa != sb:
            avoid.add(b if sa > sb else a)
        else:
            avoid.add(b if any(LINE_SEG[x] == a for x in lines) else a)
    segments = []
    for x, y in zip(stops, stops[1:]):
        a, b = x["sta"], y["sta"]
        common = [s for s, st in topo.seg.items() if a in st and b in st]
        pick = [s for s in common if s not in avoid] or common
        if not pick:
            problems["沒有共同路段", a, b] += 1
            nxt = next(s for s, st in topo.seg.items() if b in st and s not in avoid)
            segments.append({"id": nxt, "s": [topo.id[b]], "t": [y["arr"], y["dep"]], "v": [1]})
            continue
        if not segments or segments[-1]["id"] != pick[0]:
            segments.append({"id": pick[0], "s": [topo.id[a]], "t": [x["arr"], x["dep"]], "v": [1]})
        segments[-1]["s"].append(topo.id[b])
        segments[-1]["t"] += [y["arr"], y["dep"]]
        segments[-1]["v"].append(1)
    return segments


def with_terminal(trains, topo, problems):
    """小線：用抽查的車（平日休日共用）補上終點到達時刻，寫進 stops"""
    runs = defaultdict(list)
    for t in trains:
        if "stops" in t:
            s = ekitan.to_stops(t["stops"], DAY_START)
            for x, y in zip(s, s[1:]):
                runs[x["sta"], y["sta"]].append(y["arr"] - x["dep"])
    for t in trains:
        if "stops" in t:
            continue
        stops = [[n, None, d] for d, n, _ in t["deps"]]
        end = topo.own.get(clean_station_name(t["dest"]))
        run = runs.get((clean_station_name(stops[-1][0]), clean_station_name(t["dest"])))
        if end is None or not run:
            problems["缺終點行駛分鐘", stops[-1][0], t["dest"]] += 1
        else:
            stops.append([end, stops[-1][2] + round(median(run)), None])
        t["stops"] = stops


def main():
    topo = Topo()
    raw = load(RAW_DIR / "raw_timetable.json")
    metro_names = {clean_station_name(st["name"]) for s in load(METRO_DIR / "topology.json")["segments"] for st in s["stations"]}
    metro_no = {(b["schedule"], o[0]): o[1] for r in load(METRO_DIR.parent / "raw/raw_timetable.json") for b in r["boards"] for o in b["ops"]}
    ip = PassInterpolator(topo.raw)
    problems = Counter()
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    with_terminal([r for rs in raw.values() for r in rs], topo, problems)
    for day, records in raw.items():
        # 同一班車的多筆紀錄 → 合併
        merged = {}
        for r in records:
            stops = ekitan.to_stops(r["stops"], DAY_START)
            for s in stops:
                s["sta"] = topo.own.get(s["sta"], s["sta"])
            key = tuple((s["sta"], s["dep"] % 1440) for s in stops[:-1] if s["sta"] in topo.id)
            m = merged.setdefault(key, {"stops": stops, "lines": set(), "types": [], "no": None, "tails": set()})
            if len(stops) > len(m["stops"]):
                m["stops"] = stops
            m["lines"].add(r["line"])
            m["tails"].add(r["tx"].split("-")[-1])
            m["types"] += [d[2] for d in r["deps"]]
            if "op" in r:
                m["no"] = metro_no[day, r["op"]]
        result, types, companies, times = [], Counter(), Counter(), pass_times(day)
        for m in merged.values():
            kinds = {TYPES.get(k, k).split(":")[0].split("：")[0] for k in m["types"]}
            if len(kinds) > 1:
                problems["種別不一致", tuple(sorted(kinds))] += 1
            if "S-TRAIN" in kinds and "小竹向原" not in {s["sta"] for s in m["stops"]}:
                add_border(m["stops"], metro_names, times[m["no"] or min(m["tails"])])
            own = [i for i, s in enumerate(m["stops"]) if s["sta"] in topo.id]
            # 他社區間也有同名的站（相鉄、Metro 目前沒有）→ 東急區間必須連續
            lo, hi = own[0], own[-1]
            if len(own) != hi - lo + 1:
                problems["東急區間不連續", m["stops"][lo]["sta"], m["stops"][hi]["sta"]] += 1
            if hi == lo:
                problems["東急只有一站", m["stops"][lo]["sta"]] += 1
                continue
            before = outward(m["stops"][:lo + 1][::-1], metro_names) if lo else []
            after = outward(m["stops"][hi:], metro_names) if hi < len(m["stops"]) - 1 else []
            companies.update(op for op, _ in before + after)
            train = {"no": m["no"] or min(m["tails"]), "type": sorted(kinds)[0],
                     "segments": own_segments(m["stops"][lo:hi + 1], m["lines"], topo, problems)}
            for g in train["segments"]:
                g["v"][0], g["v"][-1] = 0, 3
            ip.process_train(train)
            train["segments"] = [other_seg(op, s[::-1], topo) for op, s in before[::-1]] + train["segments"] + \
                                [other_seg(op, s, topo) for op, s in after]
            result.append(train)
            types[train["type"]] += 1
        dup = ekitan.uniquify(result)
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{day}：{len(records)} 筆 → {len(result)} 班（番号重複 {dup}）{dict(types)}\n  直通 {dict(companies)}")
    for k, n in problems.most_common(40):
        print("  ⚠️", *k, n)
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
