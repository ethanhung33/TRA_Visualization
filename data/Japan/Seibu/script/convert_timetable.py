#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 西武鉄道 raw_timetable.json → 「車次為中心」格式

- 同一班車在池袋線、秩父線、有楽町線等各列一次 → 以整班車的各站時刻合併。
- 途中換番号的車切成兩班，以 coupled_with 標為直通。下行的急行、準急等過了快車區間（田無、所沢…）後站頁改標各駅停車，
  番号不變、上行也不這樣標 → 不切，全程用原本的種別。
- 直通：小竹向原 以外（東京メトロ→東急→横浜高速）的停靠站寫成 is_other 段。
- S-TRAIN 不停 小竹向原：通過時刻取自 Tokyo_Metro 班表，兩邊相同，跨公司合併才接得起來。
- 平日下行 S-TRAIN 在西武區間只能下車，西武各站不列 → 整班車取自 Tokyo_Metro 的 raw_limited.json。
- 秩父鉄道直通（休日）：横瀬 分割，往 長瀞 的半列不經 西武秩父，只剩他社區間；往 三峰口 的從 西武秩父 開出去。
- 行駛日取自 raw_dates.json（dates.py 逐日掃描）：西武園ゆうえんち 的臨時車、特急的臨時停車都只在特定日。
- 只在多摩川線、山口線內跑的車只有發車時刻：終點到達＝發車＋抽查的行駛分鐘。
"""
import json
import re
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
DAY_START = 180        # 3:00 前始發的車算前一天的深夜
BORDER = "小竹向原"
SHARED = {"池袋", BORDER}                     # 與 Metro 直通區間同名的站，不能用來判斷哪一側是西武
METRO, TOKYU, CHICHIBU = "東京メトロ", "東急電鉄", "秩父鉄道"
CHICHIBU_GATE = {"御花畑", "影森"}            # 秩父鉄道區間的第一站（從 横瀬／西武秩父 開出去）
HOLIDAYS = ROOT / "data/Japan/holidays_yearend.json"
PATHS = {METRO: "data/Japan/Tokyo_Metro/", TOKYU: "data/Japan/Tokyu/"}
NEXT = {(METRO, "渋谷"): TOKYU, (TOKYU, "横浜"): "横浜高速鉄道"}      # 再往外走，到這站換下一家


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Topo:
    def __init__(self):
        self.raw = load(JSON_DIR / "topology.json")
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.raw["segments"]}
        self.id = {n: i for s in self.seg.values() for n, i in s.items()}
        self.other = {}                        # 公司 → {整理過的站名: 對方拓樸的寫法}
        for name, path in PATHS.items():
            self.other[name] = {clean_station_name(st["name"]): st["name"]
                                for s in load(ROOT / path / "json/topology.json")["segments"] for st in s["stations"]}


def number(tx):
    return tx.split("-")[-1].split("_")[0]           # 駅探 把同一班車列兩筆時，另一筆的番号帶 _2


def kind(text):
    """「準急:東京メトロ線内各停」→ 準急；「臨時急行」→ 急行（行駛日見 raw_dates.json）"""
    t = re.split(r"[:(]", unicodedata.normalize("NFKC", text).replace("−", "-"))[0].strip()
    return re.sub(r"^臨時(?=.)", "", t)


def with_terminal(trains, problems):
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
        end = clean_station_name(t["dest"])
        run = runs.get((clean_station_name(stops[-1][0]), end))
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
            big = next((k for k in keys if k in merged and small in merged and set(small) < set(k)
                        and merged[k]["run"] & merged[small]["run"]), None)      # 不同天的是臨時停車，不是重複
            if big:
                part = merged.pop(small)
                for at, mark in part["marks"].items():
                    merged[big]["marks"].setdefault(at, mark)
                merged[big]["run"] |= part["run"]
                for no, days in part["days"].items():
                    merged[big]["days"][no] = merged[big]["days"].get(no, set()) | days
                problems["省略部分停靠站的重複紀錄，已合併", next(iter(part["marks"].values()))[1]] += 1


def pieces(m):
    """整班車 → [(番号, 種別, 停靠站)]；各站站頁上的番号變了就在那站切開；種別用該番号第一次出現的"""
    cuts = []
    for i, s in enumerate(m["stops"][:-1]):
        mark = m["marks"].get((s["sta"], s["dep"] % 1440))
        if mark and (not cuts or mark[0] != cuts[-1][0][0]):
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
        pick = [s for s, st in topo.seg.items() if a in st and b in st]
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


def other_segments(stops, way, topo, problems):
    """邊界站與以外的停靠站 → is_other 段。way："before"＝從外面開來、"after"＝開出去"""
    line = stops if way == "after" else stops[::-1]
    border = line[0]
    op = METRO if border["sta"] == BORDER else CHICHIBU if line[1]["sta"] in CHICHIBU_GATE else "他社線"
    if op == "他社線":
        problems["邊界站不對", border["sta"], line[1]["sta"]] += 1
    parts = [(op, [border])]
    for prev, s in zip(line, line[1:]):
        if (op, prev["sta"]) in NEXT:
            op = NEXT[op, prev["sta"]]
            parts.append((op, [prev]))
        parts[-1][1].append(s)
        if op in topo.other and s["sta"] not in topo.other[op]:
            problems["對方拓樸沒有這站", op, s["sta"]] += 1
    out = []
    for op, part in parts:
        if way == "before":
            part = part[::-1]
        names = topo.other.get(op, {})
        g = {"id": f"other_{op}", "s": [topo.id[border["sta"]] if p is border else names.get(p["sta"], p["sta"]) for p in part],
             "t": [x for p in part for x in (p["arr"], p["dep"])],
             "v": [0] + [1] * (len(part) - 2) + [3], "is_other": True, "system_name": op}
        if op in PATHS:
            g["system_path"] = PATHS[op]
        out.append(g)
    return out if way == "after" else out[::-1]


def pass_times(day):
    """S-TRAIN 通過 小竹向原 的時刻，取自 Tokyo_Metro 班表。番号兩家不同，用西武側相鄰停靠站的時刻對
    → {(相鄰站, 時刻, 是否往 Metro): 通過時刻}"""
    out = {}
    for t in load(ROOT / "data/Japan/Tokyo_Metro/json/timetable" / f"timetable_{day}.json"):
        for g in t["segments"]:
            if t["type"] == "S-TRAIN" and g.get("system_name") == "西武鉄道":
                if g["v"][-1] == 2:                # 西武 → Metro
                    out[clean_station_name(g["s"][-2]), g["t"][-3] % 1440, True] = g["t"][-1] % 1440
                else:
                    out[clean_station_name(g["s"][1]), g["t"][2] % 1440, False] = g["t"][0] % 1440
    return out


def split_border(item, topo, times, problems):
    """→ (停靠站, 西武區間的起訖索引)。不停 小竹向原 的直通車在這裡插入通過點"""
    stops = item["stops"]
    gate = next((i for i, s in enumerate(stops) if s["sta"] in CHICHIBU_GATE), None)
    if gate:
        return stops, 0, gate - 1
    own = [i for i, s in enumerate(stops) if s["sta"] in topo.id and s["sta"] not in SHARED]
    at = next((i for i, s in enumerate(stops) if s["sta"] == BORDER), None)
    if at is None:
        if all(s["sta"] in topo.id for s in stops) and item["type"] != "S-TRAIN":
            return stops, 0, len(stops) - 1
        if not own or not (own[0] == 0 or own[-1] == len(stops) - 1):
            return stops, 0, -1
        at = own[-1] + 1 if own[0] == 0 else own[0]
        a, b = stops[at - 1], stops[at]
        outbound = own[0] == 0
        near, tt = (a["sta"], a["dep"]) if outbound else (b["sta"], b["arr"])
        t = next((times[near, (tt + d) % 1440, outbound] for d in (0, -1, 1) if (near, (tt + d) % 1440, outbound) in times), None)
        if t is None:
            problems["Metro 班表找不到通過時刻，改用中點", item["no"], a["sta"], b["sta"]] += 1
            t = (a["dep"] + b["arr"]) // 2
        else:
            t += a["dep"] // 1440 * 1440
        assert a["dep"] <= t <= b["arr"], (item["no"], a, t, b)
        stops.insert(at, {"sta": BORDER, "arr": t, "dep": t, "pass": True})
        own = [i for i, s in enumerate(stops) if s["sta"] in topo.id and s["sta"] not in SHARED]
    if not own:
        return stops, 0, -1
    return (stops, 0, at) if own[0] < at else (stops, at, len(stops) - 1)


def build(item, topo, ip, times, problems):
    """停靠站 → 一班車（西武區間＋他社區間）"""
    stops, lo, hi = split_border(item, topo, times, problems)
    mid = stops[lo:hi + 1]
    after = other_segments(stops[hi:], "after", topo, problems) if hi < len(stops) - 1 else []
    if len(mid) == 1 and after and mid[0]["sta"] in topo.id:       # 只剩他社區間（横瀬 → 長瀞）
        return {"no": item["no"], "type": item["type"], "segments": after}
    if len(mid) < 2 or any(s["sta"] not in topo.id for s in mid):
        problems["西武區間不對", item["no"], stops[0]["sta"], stops[-1]["sta"]] += 1
        return None
    segments = own_segments(mid, topo, problems)
    before = other_segments(stops[:lo + 1], "before", topo, problems) if lo else []
    for s, inner, outer, i in ((stops[lo], segments[0], before[-1:], 0), (stops[hi], segments[-1], after[:1], -1)):
        if s.get("pass"):
            inner["v"][i] = 2
            for g in outer:
                g["v"][-1 - i] = 2              # 自家段頭（0）↔ 他社段尾（-1）
    train = {"no": item["no"], "type": item["type"], "segments": segments}
    ip.process_train(train)
    train["segments"] = before + train["segments"] + after
    return train


def gather(records, problems):
    """同一班車在各線的紀錄 → 依整班車的各站時刻合併"""
    merged = {}
    for r in records:
        stops = ekitan.to_stops(r["stops"], DAY_START)
        m = merged.setdefault(tuple((s["sta"], s["dep"] % 1440) for s in stops),
                              {"stops": stops, "marks": {}, "base": defaultdict(list), "extra": defaultdict(set)})
        if r["extra"]:
            m["extra"][number(r["tx"])] |= r["run"]
        else:
            m["base"][number(r["tx"])].append(r["run"])
        for d, n, typ in r["deps"]:
            mark = (number(r["tx"]), kind(typ))
            if m["marks"].setdefault((clean_station_name(n), d % 1440), mark) != mark:
                problems["同一站兩種番号或種別", n, str(mark), str(m["marks"][clean_station_name(n), d % 1440])] += 1
    kinds = {}                                     # (番号, 起站, 發車) → 代表日的種別
    for m in merged.values():
        if m["base"]:
            first = m["stops"][0]
            no, typ = m["marks"][min(m["marks"], key=lambda k: next(i for i, s in enumerate(m["stops"]) if (s["sta"], s["dep"] % 1440) == k))]
            kinds[no, first["sta"], first["dep"]] = typ
    for key, m in list(merged.items()):
        # 同番号有好幾筆紀錄（跨線、途中改標種別），改時刻或臨時停車只有部分紀錄看得出來 → 全部符合的日子才照這份開。
        # 途中換番号的車各自算：多摩湖線有些車只在活動日才與臨時車接成一班
        base, extra, first = m.pop("base"), m.pop("extra"), m["stops"][0]
        m["days"] = {no: (set.intersection(*base[no]) if no in base else set()) | extra.get(no, set()) for no in {*base, *extra}}
        m["run"] = set().union(*m["days"].values())
        if not m["run"]:
            del merged[key]
        elif not base:                             # 只抓到後半的紀錄時，標示已經變成各駅停車 → 用代表日同一班車的種別
            for at, (no, typ) in m["marks"].items():
                old = kinds.get((no, first["sta"], first["dep"]), typ)
                if old != typ:
                    problems["改點日的種別依代表日", no, typ, old] += 1
                    m["marks"][at] = (no, old)
    absorb(merged, problems)
    return merged


def split_at_yokoze(items, problems):
    """往 長瀞 的車在 横瀬 之前與往 三峰口 的併結，兩班各列全程 → 横瀬 以前只留往 三峰口 的"""
    for t in items:
        at = next((i for i, s in enumerate(t["stops"]) if s["sta"] == "横瀬"), 0)
        if not at or t["stops"][min(at + 1, len(t["stops"]) - 1)]["sta"] != "御花畑":
            continue
        head = [(s["sta"], s["dep"]) for s in t["stops"][:at]]
        main_ = next((u for u in items if u is not t and [(s["sta"], s["dep"]) for s in u["stops"][:at]] == head), None)
        if not main_:
            problems["横瀬 分割找不到另一半", t["no"]] += 1
            continue
        t["stops"] = t["stops"][at:]
        t["links"].append((main_, "横瀬", "split"))
        main_["links"].append((t, "横瀬", "split"))
        problems["分割", "横瀬", main_["no"], t["no"]] += 1


def trim_event(items, problems):
    """活動加班車途中換番号、接到平常就有的車時，駅探把整班車列在加班車底下，另一半的番号看不出來
    → 開頭或結尾與另一班完全相同的部分截掉，在那站標成直通"""
    starts, ends = defaultdict(list), defaultdict(list)
    for u in items:
        starts[u["stops"][0]["sta"], u["stops"][0]["dep"]].append(u)
        ends[u["stops"][-1]["sta"], u["stops"][-1]["arr"]].append(u)

    def same(a, b):                                # 首尾兩站只有發車或到達，比相鄰兩站的（發車, 到達）
        return [(x["sta"], x["dep"], y["sta"], y["arr"]) for x, y in zip(a, a[1:])] == \
               [(x["sta"], x["dep"], y["sta"], y["arr"]) for x, y in zip(b, b[1:])]

    for t in items:
        if t["op"][0] != "irregular":
            continue
        for tail in (True, False):
            s = t["stops"]
            for i in range(1, len(s) - 1):
                part = s[i:] if tail else s[:i + 1]
                near = starts[s[i]["sta"], s[i]["dep"]] if tail else ends[s[i]["sta"], s[i]["arr"]]
                u = next((u for u in near if u is not t and t["run"] <= u["run"] and same(part, u["stops"])), None)
                if u:
                    t["stops"] = [dict(x) for x in (s[:i + 1] if tail else s[i:])]
                    t["links"].append((u, s[i]["sta"], "direct"))
                    u["links"].append((t, s[i]["sta"], "direct"))
                    problems["加班車接到平常的車，截掉重複的部分", s[i]["sta"]] += 1
                    break


def s_trains(day):
    """平日下行 S-TRAIN（西武區間只能下車，各站的時刻表不列）→ 取自 Tokyo_Metro 的 raw_limited.json"""
    raw = load(ROOT / "data/Japan/Tokyo_Metro/raw/raw_limited.json")[day]
    return [{"no": r["no"], "type": "S-TRAIN", "stops": ekitan.to_stops(r["stops"], DAY_START), "links": [], "op": ("daily", [])}
            for r in raw if r["type"] == "S-TRAIN" and clean_station_name(r["stops"][-1][0]) == "小手指"]


def dated_records(raw, problems):
    """raw_timetable.json＋raw_dates.json → {day: [列車＋run（該檔所屬日期中有開的）]}，與各檔的日期"""
    dated, off = load(RAW_DIR / "raw_dates.json"), set(load(HOLIDAYS))
    pool = {"weekday": [], "holiday": []}
    for d in dated["dates"]:
        pool["holiday" if date.fromisoformat(d).weekday() >= 5 or d in off else "weekday"].append(d)
    everything = [{**r, "extra": False} for rs in raw.values() for r in rs] + [{**r, "extra": True} for r in dated["extra"]]
    with_terminal(everything, problems)
    records = {r["tx"]: r for r in everything}     # 平日休日同班表的線（多摩川線）兩邊是同一個 tx
    out = {}
    for day, days in pool.items():
        out[day] = []
        for tx, r in records.items():
            run = {d for d, b in zip(dated["dates"], dated["run"].get(tx, "")) if b == "1"} & set(days)
            if run:
                out[day].append({**r, "run": run})
    return out, pool


def main():
    topo = Topo()
    problems = Counter()
    raw, pool = dated_records(load(RAW_DIR / "raw_timetable.json"), problems)
    ip = PassInterpolator(topo.raw)
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    for day, records in raw.items():
        items, special, changed = [], Counter(), Counter()
        for m in gather(records, problems).values():
            prev = None
            for no, typ, stops in pieces(m):
                if not m["days"][no]:
                    prev = None
                    continue
                op = ekitan._op(sorted(m["days"][no]), pool[day])
                t = {"no": no, "type": typ, "stops": stops, "links": [], "op": op, "run": m["days"][no]}
                if op[0] != "daily":
                    special[op[0], typ, len(m["days"][no]), f"{stops[0]['sta']}→{stops[-1]['sta']}"] += 1
                if prev:
                    prev["links"].append((t, stops[0]["sta"], "direct"))
                    t["links"].append((prev, stops[0]["sta"], "direct"))
                    changed[stops[0]["sta"], prev["type"], typ] += 1
                items.append(t)
                prev = t

        split_at_yokoze(items, problems)
        trim_event(items, problems)
        items += s_trains(day)

        result, times = [], pass_times(day)
        for t in items:
            train = t["train"] = build(t, topo, ip, times, problems)
            if train is None:
                continue
            op, dates = t["op"]
            if op == "irregular":
                train["operation"], train["dates"] = "irregular", dates
            elif op == "except":
                train["exclude_dates"] = dates
            result.append(train)
        dup = ekitan.uniquify(result)
        for t in items:                            # 番号定案後才能互指
            links = [{"train_id": o["train"]["no"], "station_id": topo.id[sta], "action": act}
                     for o, sta, act in t["links"] if o["train"]]
            if t["train"] and links:
                t["train"]["coupled_with"] = links
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        through = Counter(s["system_name"] for t in result for s in t["segments"] if s.get("is_other"))
        print(f"{day}：{len(records)} 筆 → {len(result)} 班（番号重複 {dup}）{dict(Counter(t['type'] for t in result))}"
              f"\n  直通 {dict(through)}｜途中換番号/種別 {dict(changed)}")
        for k, n in special.items():
            print("  非每日", *k, n)
    for k, n in problems.most_common(60):
        print("  ⚠️", *k, n)
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
