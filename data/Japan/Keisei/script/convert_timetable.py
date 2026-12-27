#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 京成電鉄 raw_timetable.json → 「車次為中心」格式

- 同一班車在本線、押上線、スカイアクセス線等各列一次 → 以整班車的各站時刻合併。
- 京成高砂 以東有三個方向：本線、成田スカイアクセス線、北総線。後兩者共用軌道、站名相同，以列車判斷：
  有停成田湯川、或直接從 高砂以西 跳到 空港／新鎌ケ谷 的是スカイアクセス線；其餘在高砂轉出去的是北総線（他社）。
- 拓樸外的站從邊界站往外走，在公司交界處換公司，記成 is_other 段。
- 途中（高砂、津田沼）換番号或種別的車切成兩班，以 coupled_with 標為直通。
- 金町線、松戸線的線內列車只有發車時刻：終點到達＝前一站發車＋抽查的行駛分鐘。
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
AIRPORT = {"空港第2ビル", "成田空港"}
TAKASAGO, AOTO, NIPPORI = "京成高砂", "青砥", "日暮里"
TOEI, KEIKYU, HOKUSO, SHIBAYAMA = "都営交通", "京急電鉄", "北総鉄道", "芝山鉄道"
PATHS = {TOEI: "data/Japan/Toei/", KEIKYU: "data/Japan/Keikyu/"}      # 收錄後補上其他公司
FIRST = {"押上": TOEI, TAKASAGO: HOKUSO, "東成田": SHIBAYAMA}          # 京成邊界站 → 隔壁公司


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Topo:
    def __init__(self):
        self.raw = load(JSON_DIR / "topology.json")
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.raw["segments"]}
        self.id = {n: i for s in self.seg.values() for n, i in s.items()}
        self.own = {clean_station_name(n): n for n in self.id}
        main = list(self.seg["main"])
        self.west = set(main[:main.index(TAKASAGO)]) | set(self.seg["oshiage"])        # 高砂以西
        self.access = set(self.seg["skyaccess"]) - {TAKASAGO} - AIRPORT                # 只有スカイアクセス線有的站
        self.east = set(main[main.index(TAKASAGO) + 1:]) - AIRPORT                     # 只有本線有的站


def borrow_page(trains):
    """松戸線→千葉線的車在兩線番号不同（303→703F），爬蟲把松戸線那筆當成線內車沒抓 → 找涵蓋它的整班車頁"""
    at = defaultdict(list)
    for t in trains:
        if "stops" in t:
            t["_have"] = {(s["sta"], s["dep"] % 1440) for s in ekitan.to_stops(t["stops"], DAY_START)}
            for x in t["_have"]:
                at[x].append(t)
    for t in trains:
        if "stops" not in t:
            want = {(clean_station_name(n), d % 1440) for d, n, _ in t["deps"]}
            page = next((p for p in at[min(want)] if want <= p["_have"]), None)
            if page:
                t["stops"], t["opday"] = page["stops"], page["opday"]
    for t in trains:
        t.pop("_have", None)


def pieces(m):
    """整班車 → [(番号, 種別, 停靠站)]；各站站頁上的番号或種別變了就在那站切開"""
    cuts = []
    for i, s in enumerate(m["stops"][:-1]):
        mark = m["marks"].get((s["sta"], s["dep"] % 1440))
        if mark and (not cuts or mark != cuts[-1][0]):
            cuts.append((mark, i if cuts else 0))
    ends = [i for _, i in cuts[1:]] + [len(m["stops"]) - 1]
    return [(no, typ, [dict(s) for s in m["stops"][a:z + 1]]) for ((no, typ), a), z in zip(cuts, ends)]


def with_terminal(trains, topo, problems):
    """沒抓列車頁的車：用抽查的車（平日休日共用）補上終點到達時刻，寫進 stops"""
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


def route_of(stops, topo):
    """→ 'access'／'hokuso'／None（高砂以東走哪條）"""
    names = {s["sta"] for s in stops}
    if "成田湯川" in names:
        return "access"
    if names & topo.east or not names & (topo.west | {TAKASAGO}):
        return None
    if names & AIRPORT:
        return "access"
    return "hokuso" if names & topo.access else None


def add_takasago(stops, topo, minutes):
    """往スカイアクセス線、北総線的車通過高砂時補上通過時刻。
    不補的話，日暮里→空港第2ビル 兩站都在本線上，會被畫成走本線；北総線的車則找不到與京成的交界。"""
    beyond = topo.access | AIRPORT
    for i, (x, y) in enumerate(zip(stops, stops[1:])):
        a, b = x["sta"], y["sta"]
        if a in topo.west and b in beyond:
            t = x["dep"] + (1.5 if a == AOTO else minutes["down"] + 1.2)
        elif b in topo.west and a in beyond:
            t = y["arr"] - (1.5 if b == AOTO else minutes["up"] + 1.2)
        else:
            continue
        return stops[:i + 1] + [{"sta": TAKASAGO, "arr": t, "dep": t, "pass": True}] + stops[i + 1:]
    return stops


def outward(stops, toei):
    """從京成邊界站往外的停靠站（第 0 站＝邊界站）→ [(公司, 停靠站)]，交界站在兩段各記一次。"""
    op = FIRST.get(stops[0]["sta"])
    if op is None:
        raise ValueError(f"不明的他社區間：{[s['sta'] for s in stops]}")
    out = [(op, [stops[0]])]
    for prev, s in zip(stops, stops[1:]):
        if op == TOEI and s["sta"] not in toei:
            op = KEIKYU
            out.append((op, [prev]))
        out[-1][1].append(s)
    return [x for x in out if len(x[1]) > 1]


def other_seg(op, stops, topo, edge):
    """edge＝京成的邊界站；北総線的 東松戸 等與京成同名，仍以站名記錄，才不會被當成京成的停靠站。"""
    seg = {"id": f"other_{op}", "s": [topo.id[edge] if s["sta"] == edge else s["sta"] for s in stops],
           "t": [x for s in stops for x in (s["arr"], s["dep"])], "v": [2 if s.get("pass") else v for s, v in zip(stops, [0] + [1] * (len(stops) - 2) + [3])],
           "is_other": True, "system_name": op}
    if op in PATHS:
        seg["system_path"] = PATHS[op]
    return seg


def own_segments(stops, access, topo, problems):
    segments = []
    for x, y in zip(stops, stops[1:]):
        a, b = x["sta"], y["sta"]
        pick = [s for s, st in topo.seg.items() if a in st and b in st]
        if len(pick) > 1:                      # 空港第2ビル〜成田空港、高砂〜空港 兩線都有
            pick = [s for s in pick if (s == "skyaccess") == access]
        vy = 2 if y.get("pass") else 1
        if not pick:                           # 跨線且交會站沒停 → 交給 PassInterpolator 找路
            problems["交會站未停，沿拓樸找路", a, b] += 1
            nxt = next(s for s, st in topo.seg.items() if b in st and (s == "skyaccess") == (access and b in topo.seg["skyaccess"]))
            segments.append({"id": nxt, "s": [topo.id[b]], "t": [y["arr"], y["dep"]], "v": [vy]})
            continue
        if not segments or segments[-1]["id"] != pick[0]:
            segments.append({"id": pick[0], "s": [topo.id[a]], "t": [x["arr"], x["dep"]], "v": [2 if x.get("pass") else 1]})
        segments[-1]["s"].append(topo.id[b])
        segments[-1]["t"] += [y["arr"], y["dep"]]
        segments[-1]["v"].append(vy)
    for g in segments:
        for k, v in ((0, 0), (-1, 3)):
            if g["v"][k] != 2:
                g["v"][k] = v
    return segments


def build(no, typ, stops, route, topo, toei, ip, problems):
    """停靠站 → 一班車（京成區間＋兩端的他社區間）"""
    foreign = topo.access if route == "hokuso" else set()
    own = [i for i, s in enumerate(stops) if s["sta"] in topo.id and s["sta"] not in foreign]
    lo, hi = own[0], own[-1]
    if len(own) != hi - lo + 1:
        problems["京成區間不連續", stops[lo]["sta"], stops[hi]["sta"]] += 1
    if hi == lo:
        problems["京成只有一站", no, stops[lo]["sta"]] += 1
        return None
    before = outward(stops[:lo + 1][::-1], toei) if lo else []
    after = outward(stops[hi:], toei) if hi < len(stops) - 1 else []
    train = {"no": no, "type": typ, "segments": own_segments(stops[lo:hi + 1], route == "access", topo, problems)}
    ip.process_train(train)
    train["segments"] = [other_seg(op, s[::-1], topo, stops[lo]["sta"]) for op, s in before[::-1]] + train["segments"] + \
                        [other_seg(op, s, topo, stops[hi]["sta"]) for op, s in after]
    return train


def main():
    topo = Topo()
    raw = load(RAW_DIR / "raw_timetable.json")
    toei = {clean_station_name(st["name"]) for s in load(ROOT / "data/Japan/Toei/json/topology.json")["segments"]
            if s["id"] == "asakusa" for st in s["stations"]}
    ip = PassInterpolator(topo.raw)
    problems = Counter()
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    for rs in raw.values():
        borrow_page(rs)
    with_terminal([r for rs in raw.values() for r in rs], topo, problems)
    for day, records in raw.items():
        merged = {}
        for r in records:
            stops = ekitan.to_stops(r["stops"], DAY_START)
            for s in stops:
                s["sta"] = topo.own.get(s["sta"], s["sta"])
            key = tuple((s["sta"], s["dep"] % 1440) for s in stops)
            m = merged.setdefault(key, {"stops": stops, "types": set(), "marks": {}, "opday": r.get("opday", "")})
            for d, n, typ in r["deps"]:
                typ = typ.split(":")[0]             # 「快速:都営浅草線内通過」
                m["types"].add(typ)
                mark = (r["tx"].split("-")[-1], typ)
                if m["marks"].setdefault((topo.own[clean_station_name(n)], d % 1440), mark) != mark:
                    problems["同一站兩種番号或種別", n, str(mark)] += 1
        # 停青砥的スカイライナー 日暮里⇄青砥 的行駛分鐘 → 推算不停青砥的車通過高砂的時刻
        runs = defaultdict(list)
        for m in merged.values():
            if "スカイライナー" in m["types"]:
                for x, y in zip(m["stops"], m["stops"][1:]):
                    if {x["sta"], y["sta"]} == {NIPPORI, AOTO}:
                        runs["down" if x["sta"] == NIPPORI else "up"].append(y["arr"] - x["dep"])
        minutes = {k: median(runs[k]) if runs[k] else 8 for k in ("down", "up")}

        result, links, types, companies, special, changed = [], [], Counter(), Counter(), Counter(), Counter()
        for m in merged.values():
            route = route_of(m["stops"], topo)
            if route:
                m["stops"] = add_takasago(m["stops"], topo, minutes)
            kind, dates = ekitan.classify_operation(m["opday"])
            if m["opday"]:
                special[m["opday"], str(sorted(m["types"])), kind] += 1
            prev = None
            for no, typ, stops in pieces(m):
                train = build(no, typ, stops, route, topo, toei, ip, problems)
                if train is None:
                    continue
                if kind == "irregular":
                    train["operation"], train["dates"] = "irregular", dates
                elif kind == "except":
                    train["exclude_dates"] = dates
                if prev:
                    links.append((prev, train, topo.id[stops[0]["sta"]]))
                    changed[stops[0]["sta"], prev["type"], typ] += 1
                prev = train
                companies.update(s["system_name"] for s in train["segments"] if s.get("is_other"))
                types[typ] += 1
                result.append(train)
        dup = ekitan.uniquify(result)
        for x, y, sid in links:                    # 番号定案後才能互指
            x.setdefault("coupled_with", []).append({"train_id": y["no"], "station_id": sid, "action": "direct"})
            y.setdefault("coupled_with", []).append({"train_id": x["no"], "station_id": sid, "action": "direct"})
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{day}：{len(records)} 筆 → {len(result)} 班（番号重複 {dup}）{dict(types)}\n  直通 {dict(companies)}｜日暮里⇄青砥 {minutes}\n  途中換番号/種別 {dict(changed)}")
        for k, n in special.items():
            print("  運転日", *k, n)
    for k, n in problems.most_common(40):
        print("  ⚠️", *k, n)
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
