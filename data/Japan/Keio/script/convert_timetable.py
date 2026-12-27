#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 京王電鉄 raw_timetable.json → 「車次為中心」格式

- 同一班車在京王線、相模原線、京王新線等各列一次 → 以整班車的各站時刻合併。
- 京王ライナー 在駅探有兩筆（7003、7003_2），後者省略只供上車的明大前 → 併進停靠站完整的那筆。
- 途中換番号或種別的車（京王多摩センター 特急→各駅停車…）切成兩班，以 coupled_with 標為直通。
- 新線新宿 與 新宿 在拓樸是同一站；新線新宿 以東是都営新宿線，記成 is_other 段。
- 競馬場線、動物園線的線內列車只有發車時刻：終點到達＝發車＋抽查的行駛分鐘。
"""
import json
import sys
import unicodedata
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
BORDER, TOEI, TOEI_PATH = "新宿", "都営交通", "data/Japan/Toei/"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Topo:
    def __init__(self):
        self.raw = load(JSON_DIR / "topology.json")
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.raw["segments"]}
        self.id = {n: i for s in self.seg.values() for n, i in s.items()}
        self.own = {clean_station_name(n): n for n in self.id} | {"新線新宿": BORDER}

    def name(self, raw):
        n = clean_station_name(raw)
        return self.own.get(n, n)


def number(tx):
    return tx.split("-")[-1].split("_")[0]          # 同番号的另一筆會加 _1、_2


def kind(text):
    return unicodedata.normalize("NFKC", text).split(":")[0]      # 「特急:…」的附註、全形的 Ｍｔ．ＴＡＫＡＯ


def with_terminal(trains, topo, problems):
    """沒抓列車頁的車：用抽查的車（平日休日共用）補上終點到達時刻，寫進 stops"""
    runs = defaultdict(list)
    for t in trains:
        if "stops" in t:
            s = ekitan.to_stops(t["stops"], DAY_START)
            for x, y in zip(s, s[1:]):
                runs[topo.name(x["sta"]), topo.name(y["sta"])].append(y["arr"] - x["dep"])
    for t in trains:
        if "stops" in t:
            continue
        stops = [[n, None, d] for d, n, _ in t["deps"]]
        end = topo.name(kind(t["dest"]))
        run = runs.get((topo.name(stops[-1][0]), end))
        if not run:
            problems["缺終點行駛分鐘", stops[-1][0], t["dest"]] += 1
        else:
            stops.append([end, stops[-1][2] + round(median(run)), None])
        t["stops"] = stops


def absorb(merged, problems):
    """同番号、停靠站全部包含在另一筆裡的紀錄 → 併進停靠站較多的那筆（種別與番号的標示也帶過去）"""
    by_no = defaultdict(list)
    for key, m in merged.items():
        for no in {no for no, _ in m["marks"].values()}:
            by_no[no].append(key)
    for keys in by_no.values():
        for small in sorted(keys, key=len):
            big = next((k for k in keys if k in merged and small in merged and len(k) > len(small) and set(small) < set(k)), None)
            if big:
                part = merged.pop(small)
                for at, mark in part["marks"].items():
                    merged[big]["marks"].setdefault(at, mark)
                problems["省略部分停靠站的重複紀錄，已合併", next(iter(part["marks"].values()))[1]] += 1


def pieces(m):
    """整班車 → [(番号, 種別, 停靠站)]；各站站頁上的番号或種別變了就在那站切開"""
    cuts = []
    for i, s in enumerate(m["stops"][:-1]):
        mark = m["marks"].get((s["sta"], s["dep"] % 1440))
        if mark and (not cuts or mark != cuts[-1][0]):
            cuts.append((mark, i if cuts else 0))
    ends = [i for _, i in cuts[1:]] + [len(m["stops"]) - 1]
    return [(no, typ, [dict(s) for s in m["stops"][a:z + 1]]) for ((no, typ), a), z in zip(cuts, ends)]


def own_segments(stops, topo, problems):
    segments = []

    def add(seg, *points):
        for p in points:
            if not segments or segments[-1]["id"] != seg:
                segments.append({"id": seg, "s": [], "t": [], "v": []})
            g = segments[-1]
            if g["s"] and g["s"][-1] == topo.seg[seg][p["sta"]]:
                continue
            g["s"].append(topo.seg[seg][p["sta"]])
            g["t"] += [p["arr"], p["dep"]]
            g["v"].append(1)

    for x, y in zip(stops, stops[1:]):
        a, b = x["sta"], y["sta"]
        pick = [s for s, st in topo.seg.items() if a in st and b in st]      # 新宿〜笹塚 有兩線：直達的走京王線（排在前）
        if pick:
            add(pick[0], x, y)
            continue
        problems["交會站未停，沿拓樸找路", a, b] += 1                          # 交給 PassInterpolator
        if not segments:
            add(next(s for s, st in topo.seg.items() if a in st), x)
        add(next(s for s, st in topo.seg.items() if b in st), y)
    for g in segments:
        g["v"][0], g["v"][-1] = 0, 3
    return segments


def toei_seg(stops, topo):
    return {"id": f"other_{TOEI}", "s": [topo.id[BORDER] if s["sta"] == BORDER else s["sta"] for s in stops],
            "t": [x for s in stops for x in (s["arr"], s["dep"])], "v": [0] + [1] * (len(stops) - 2) + [3],
            "is_other": True, "system_name": TOEI, "system_path": TOEI_PATH}


def interpolators(topo):
    """新宿〜笹塚 兩線等長，不停笹塚的車會分不出走哪條 → 京王線、京王新線的車各用一份只含自己那條的拓樸"""
    return {line: PassInterpolator({**topo.raw, "segments": [s for s in topo.raw["segments"] if s["id"] != other]})
            for line, other in (("keio", "shinsen"), ("shinsen", "keio_shinjuku"))}


def build(no, typ, stops, topo, ips, problems):
    """停靠站 → 一班車（京王區間＋都営區間）"""
    own = [i for i, s in enumerate(stops) if s["sta"] in topo.id]
    if not own:
        problems["整段都在都営", no] += 1
        return None
    lo, hi = own[0], own[-1]
    # 市ケ谷以東沒有與京王同名的站；都営區間只會在 新宿 的外側
    if (lo and stops[lo]["sta"] != BORDER) or (hi < len(stops) - 1 and stops[hi]["sta"] != BORDER) or len(own) != hi - lo + 1:
        problems["邊界不是新宿", no, stops[lo]["sta"], stops[hi]["sta"]] += 1
    if hi == lo:
        problems["京王只有一站", no, stops[lo]["sta"]] += 1
        return None
    train = {"no": no, "type": typ, "segments": own_segments(stops[lo:hi + 1], topo, problems)}
    ips["shinsen" if any(s["id"] == "shinsen" for s in train["segments"]) else "keio"].process_train(train)
    if lo:
        train["segments"].insert(0, toei_seg(stops[:lo + 1], topo))
    if hi < len(stops) - 1:
        train["segments"].append(toei_seg(stops[hi:], topo))
    return train


def main():
    topo = Topo()
    raw = load(RAW_DIR / "raw_timetable.json")
    ips = interpolators(topo)
    problems = Counter()
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    with_terminal([r for rs in raw.values() for r in rs], topo, problems)
    for day, records in raw.items():
        merged = {}
        for r in records:
            stops = ekitan.to_stops(r["stops"], DAY_START)
            for s in stops:
                s["sta"] = topo.name(s["sta"])
            m = merged.setdefault(tuple((s["sta"], s["dep"] % 1440) for s in stops),
                                  {"stops": stops, "marks": {}, "opday": r.get("opday", "")})
            for d, n, typ in r["deps"]:
                mark = (number(r["tx"]), kind(typ))
                if m["marks"].setdefault((topo.name(n), d % 1440), mark) != mark:
                    problems["同一站兩種番号或種別", n, str(mark), str(m["marks"][topo.name(n), d % 1440])] += 1

        absorb(merged, problems)
        result, links, types, special, changed = [], [], Counter(), Counter(), Counter()
        for m in merged.values():
            op, dates = ekitan.classify_operation(m["opday"])
            if m["opday"]:
                special[m["opday"], op] += 1
            prev = None
            for no, typ, stops in pieces(m):
                train = build(no, typ, stops, topo, ips, problems)
                if train is None:
                    continue
                if op == "irregular":
                    train["operation"], train["dates"] = "irregular", dates
                elif op == "except":
                    train["exclude_dates"] = dates
                if prev:
                    links.append((prev, train, topo.id[stops[0]["sta"]]))
                    changed[stops[0]["sta"], prev["type"], typ] += 1
                prev = train
                types[typ] += 1
                result.append(train)
        dup = ekitan.uniquify(result)
        for x, y, sid in links:                    # 番号定案後才能互指
            x.setdefault("coupled_with", []).append({"train_id": y["no"], "station_id": sid, "action": "direct"})
            y.setdefault("coupled_with", []).append({"train_id": x["no"], "station_id": sid, "action": "direct"})
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        through = sum(any(s.get("is_other") for s in t["segments"]) for t in result)
        print(f"{day}：{len(records)} 筆 → {len(result)} 班（番号重複 {dup}）{dict(types)}\n  直通都営 {through}｜途中換番号/種別 {dict(changed)}")
        for k, n in special.items():
            print("  運転日", *k, n)
    for k, n in problems.most_common(40):
        print("  ⚠️", *k, n)
    for line, ip in ips.items():
        print(f"{line} 內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
