#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 西日本鉄道 raw_timetable.json＋raw_dates.json → 「車次為中心」格式

- 直通太宰府線、甘木線的車在各線各列一次 → 以整班車的各站時刻合併。
- 直通太宰府線的車有些在兩線番号不同（6090→3101），另有途中變更種別的車（「急行：筑紫より普通」）
  → 在番号或種別改變的車站切成兩班，以 coupled_with 標為直通。
- 只在太宰府線、貝塚線內跑的車只有發車時刻：終點到達＝發車＋抽查的行駛分鐘。
- 行駛日取自 raw_dates.json（dates.py 逐日掃描）。
- Nライナー 不在駅探 → NLINER（官網頁面的時刻）。
"""
import json
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import date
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
SEG = {"天神大牟田線": "omuta", "太宰府線": "dazaifu", "甘木線": "amagi", "貝塚線": "kaizuka"}
DAY_START = 180        # 3:00 前始發的車算前一天的深夜
# 平日班表每天一班（https://www.nishitetsu.jp/train/service/nliner/）。天神、薬院 只能上車，其餘只能下車；到達時刻即發車時刻
NLINER = {"no": "|Nライナー", "type": "Nライナー", "stops": [
    ("西鉄福岡", 1151), ("薬院", 1154), ("西鉄二日市", 1169), ("西鉄久留米", 1187), ("花畑", 1189),
    ("大善寺", 1195), ("西鉄柳川", 1205), ("新栄町", 1218), ("大牟田", 1221)]}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def number(tx):
    return tx.split("-")[-1].split("_")[0]


def kinds(text):
    """「急行:筑紫より普通」→ (急行, 筑紫, 普通)；沒有變更 → (急行, None, None)"""
    now, _, later = unicodedata.normalize("NFKC", text).partition(":")
    at, _, new = later.partition("より")
    return now.strip(), clean_station_name(at) if new else None, new.strip() or None


def with_terminal(records, problems):
    """沒抓列車頁的車：其實是直通車的一段就用那班車的各站時刻，否則以抽查的車（平日休日共用）補上終點到達時刻"""
    runs, passing = defaultdict(list), defaultdict(list)
    for r in records:
        if "stops" in r:
            s = ekitan.to_stops(r["stops"], DAY_START)
            for x, y in zip(s, s[1:]):
                runs[x["sta"], y["sta"]].append(y["arr"] - x["dep"])
            for x in s[:-1]:
                passing[x["sta"], x["dep"] % 1440].append(r)
    for r in records:
        if "stops" in r:
            continue
        at = [passing[n, d % 1440] for d, n, _ in r["deps"]]
        whole = next((x for x in at[0] if x["run"] & r["run"] and all(any(x is y for y in a) for a in at)), None)
        if whole:
            r["stops"] = whole["stops"]
            continue
        stops = [[n, None, d] for d, n, _ in r["deps"]]
        end = clean_station_name(r["dest"])
        run = runs.get((stops[-1][0], end))
        if run:
            stops.append([end, stops[-1][2] + round(median(run)), None])
        else:
            problems["缺終點行駛分鐘", stops[-1][0], r["dest"]] += 1
        r["stops"] = stops


def service_days(r, dates):
    """行駛日。3 點前發車、開過 3 點的車（終夜運転）在 3 點後的車站會列在隔天的頁面 → 都算發車那一晚"""
    days = {d for d, b in zip(dates, r["bits"]) if b == "1"}
    if not r["extra"]:
        return days
    t = [x % 1440 for _, a, d in r["stops"] for x in (a, d) if x is not None]
    if not t[0] < DAY_START <= t[-1]:
        return days
    if all(d % 1440 >= DAY_START for d, _, _ in r["deps"]):          # 掃描站都在 3 點後 → 全部往前一天
        return {dates[dates.index(d) - 1] for d in days if dates.index(d)}
    return {d for d in days if not dates.index(d) or dates[dates.index(d) - 1] not in days}


def dated_records(problems):
    """→ {day: [列車＋run（該檔所屬日期中有開的）]}，與各檔的日期"""
    raw, dated, off = load(RAW_DIR / "raw_timetable.json"), load(RAW_DIR / "raw_dates.json"), set(load(JSON_DIR / "holidays.json"))
    pool = {"weekday": [], "holiday": []}
    for d in dated["dates"]:
        pool["holiday" if date.fromisoformat(d).weekday() >= 5 or d in off else "weekday"].append(d)
    records = {r["tx"]: {**r, "extra": False} for rs in raw.values() for r in rs}
    records.update({r["tx"]: {**r, "extra": True} for r in dated["extra"]})
    for tx, r in records.items():
        r["bits"] = dated["run"].get(tx, "")
        r["run"] = service_days(r, dated["dates"])
    with_terminal(records.values(), problems)
    return {day: [{**r, "run": r["run"] & set(days)} for r in records.values() if r["run"] & set(days)]
            for day, days in pool.items()}, pool


def gather(records, problems):
    """同一班車在各線、各種別的紀錄 → 依整班車的各站時刻合併（番号在各線可能不同）"""
    groups = defaultdict(list)
    for r in sorted(records, key=lambda r: r["extra"]):
        stops = ekitan.to_stops(r["stops"], DAY_START)
        marks = {}
        for d, n, typ in r["deps"]:
            now, at, new = kinds(typ)
            marks[clean_station_name(n), d % 1440] = now
            if at:
                marks.update({(x["sta"], x["dep"] % 1440): new for x in stops[:-1] if x["sta"] == at})
        same = groups[tuple((x["sta"], x["dep"] % 1440) for x in stops)]
        # 時刻相同、但種別或番号有別的是不同日子的另一班（平時 急行、正月 初詣号）
        m = next((m for m in same if all(m["marks"].get(k, v) == v for k, v in marks.items())
                  and m["nos"].get(r["line"], number(r["tx"])) == number(r["tx"])), None)
        if not m:
            m = {"stops": stops, "marks": {}, "nos": {}, "runs": defaultdict(set)}
            same.append(m)
        m["marks"].update(marks)
        m["nos"][r["line"]] = number(r["tx"])
        # 變更種別的車在同一線有前後兩筆，日子相同；代表日與臨時的紀錄則互補
        m["runs"][r["line"]] |= r["run"]
    merged = [m for same in groups.values() for m in same]
    for m in merged:
        m["run"] = set.union(*m["runs"].values())
        if any(x != m["run"] for x in m["runs"].values()):
            problems["各線紀錄的行駛日不一致", str(m["nos"])] += 1
    seen = defaultdict(set)
    for m in merged:
        for key in ((x["sta"], x["dep"] % 1440, y["sta"]) for x, y in zip(m["stops"], m["stops"][1:])):
            if seen[key] & m["run"]:
                problems["同站同時刻往同一站有兩班", str(m["nos"]), key[0]] += 1
            seen[key] |= m["run"]
    return merged


def pieces(m, seg_ids):
    """→ [(番号, 種別, 停靠站)]；番号或種別變了就在那站切開"""
    line = {SEG[k]: no for k, no in m["nos"].items()}
    typ = next(m["marks"][k] for k in ((x["sta"], x["dep"] % 1440) for x in m["stops"][:-1]) if k in m["marks"])
    no, cuts = None, []
    for i, (x, y) in enumerate(zip(m["stops"], m["stops"][1:])):
        typ = m["marks"].get((x["sta"], x["dep"] % 1440), typ)
        seg = next((s for s, st in seg_ids.items() if x["sta"] in st and y["sta"] in st), None)
        no = line.get(seg, no or next(iter(line.values())))
        if not cuts or (no, typ) != cuts[-1][:2]:
            cuts.append((no, typ, i))
    ends = [i for *_, i in cuts[1:]] + [len(m["stops"]) - 1]
    return [(no, k, [dict(x) for x in m["stops"][a:z + 1]]) for (no, k, a), z in zip(cuts, ends)]


def segments_of(stops, seg_ids, problems):
    segments = []

    def add(seg, *points):
        for p in points:
            if not segments or segments[-1]["id"] != seg:
                segments.append({"id": seg, "s": [], "t": [], "v": []})
            g, sid = segments[-1], seg_ids[seg][p["sta"]]
            if g["s"] and g["s"][-1] == sid:
                continue
            g["s"].append(sid)
            g["t"] += [p["arr"], p["dep"]]
            g["v"].append(1)

    for x, y in zip(stops, stops[1:]):
        pick = [s for s, st in seg_ids.items() if x["sta"] in st and y["sta"] in st]
        if pick:
            add(pick[0], x, y)
            continue
        problems["交會站未停，沿拓樸找路", x["sta"], y["sta"]] += 1          # 交給 PassInterpolator
        if not segments:
            add(next(s for s, st in seg_ids.items() if x["sta"] in st), x)
        add(next(s for s, st in seg_ids.items() if y["sta"] in st), y)
    for g in segments:
        g["v"][0], g["v"][-1] = 0, 3
    return segments


def main():
    topo = load(JSON_DIR / "topology.json")
    seg_ids = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in topo["segments"]}
    sid = {n: i for st in seg_ids.values() for n, i in st.items()}
    problems, ip = Counter(), PassInterpolator(topo)
    raw, pool = dated_records(problems)
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    for day, records in raw.items():
        result, links, special, changed = [], [], Counter(), Counter()
        for m in gather(records, problems):
            op, dates = ekitan._op(sorted(m["run"]), pool[day])
            prev = None
            for no, typ, stops in pieces(m, seg_ids):
                train = {"no": no, "type": typ, "segments": segments_of(stops, seg_ids, problems)}
                if op == "irregular":
                    train["operation"], train["dates"] = "irregular", dates
                elif op == "except":
                    train["exclude_dates"] = dates
                if op != "daily":
                    special[op, len(dates), dates[0], typ] += 1
                if prev:
                    links.append((prev, train, sid[stops[0]["sta"]]))
                    changed[stops[0]["sta"], prev["type"], typ if typ != prev["type"] else "換番号"] += 1
                ip.process_train(train)
                result.append(train)
                prev = train
        if day == "weekday":
            train = {"no": NLINER["no"], "type": NLINER["type"],
                     "segments": segments_of([{"sta": n, "arr": t, "dep": t} for n, t in NLINER["stops"]], seg_ids, problems)}
            ip.process_train(train)
            result.append(train)
        dup = ekitan.uniquify(result)
        for x, y, station in links:                # 番号定案後才能互指
            x.setdefault("coupled_with", []).append({"train_id": y["no"], "station_id": station, "action": "direct"})
            y.setdefault("coupled_with", []).append({"train_id": x["no"], "station_id": station, "action": "direct"})
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{day}：{len(records)} 筆 → {len(result)} 班（番号重複 {dup}）{dict(Counter(t['type'] for t in result))}"
              f"\n  途中變更種別／番号 {dict(changed)}")
        for k, n in sorted(special.items(), key=str):
            print("  非每日", *k, n)
    for k, n in problems.most_common(40):
        print("  ⚠️", *k, n)
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
