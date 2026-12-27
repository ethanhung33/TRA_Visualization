#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 東武鉄道 raw_timetable.json → 「車次為中心」格式

- 同一班車在伊勢崎線、日光線、鬼怒川線等各列一次 → 以整班車的各站時刻合併。
- 途中換種別或番号的普通車切成兩班，以 coupled_with 標為直通；特急只換番号（下今市 1001 → 1101），不切。
- リバティ 在 春日部、東武動物公園、館林、下今市 等站分割／併結 → 共用區間只留一班（couple）。
- 直通：押上（半蔵門線→東急）、北千住（日比谷線）、和光市（有楽町・副都心線→東急→横浜高速／相鉄）、
  栗橋（JR 特急）、新藤原（野岩鉄道→会津鉄道）以外的停靠站寫成 is_other 段。
- SL大樹 的行駛日取自官網日曆（sl_calendar.py）；東武區間只能下車的下行 THライナー 站頁沒列，取自 Tokyo_Metro。
- 只在亀戸線、大師線內跑的車只有發車時刻：終點到達＝發車＋抽查的行駛分鐘。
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
# 不加「特急」的種別；其餘都是特急的列車名（けごん、りょうもう、スカイツリーライナー…）
PLAIN = {"普通", "区間準急", "準急", "区間急行", "急行", "快速", "快速急行", "川越特急", "Fライナー", "THライナー", "TJライナー",
         "SL大樹", "SL大樹ふたら", "DL大樹", "DL大樹ふたら"}
# SL大樹 官網的運行模式（sl_calendar.json）→ [(種別, 開哪幾號)]；71、72 號是 SL大樹ふたら，H（特別運行）沒有公布班次
PATTERNS = {"A": [("SL大樹", "12345678")], "B": [("SL大樹ふたら", ["71", "72"]), ("SL大樹", "6")],
            "C": [("SL大樹", "1256"), ("DL大樹", "3478")], "D": [("SL大樹", "1256")],
            "E": [("SL大樹ふたら", ["71", "72"]), ("SL大樹", "12678")], "F": [("DL大樹", "1256")], "G": [("SL大樹", "3478")]}
HOLIDAYS = ROOT / "data/Japan/holidays_yearend.json"      # 與 setting.json 的 holiday_calendar 相同
RENAME = {"AIZUマウントエクスプレス": "快速AIZUマウントエクスプレス"}      # 與 JR_East 的寫法一致
WEST = {"tojo", "ogose"}                      # 東上線系統與其他線不相連，霞ケ関、池袋 等站名要分開看

METRO, TOKYU, JR = "東京メトロ", "東急電鉄", "JR東日本"
PATHS = {METRO: "data/Japan/Tokyo_Metro/", TOKYU: "data/Japan/Tokyu/", JR: "data/Japan/JR_East/"}
FIRST = {"押上": METRO, "北千住": METRO, "和光市": METRO, "栗橋": JR, "新藤原": "野岩鉄道"}      # 邊界站 → 隔壁公司
# 再往外走，到這站換下一家
NEXT = {(METRO, "渋谷"): TOKYU, (TOKYU, "横浜"): "横浜高速鉄道", (TOKYU, "新横浜"): "相模鉄道",
        ("野岩鉄道", "会津高原尾瀬口"): "会津鉄道", ("会津鉄道", "西若松"): JR}
# JR 特急在 栗橋 換線但不載客：大宮 起到 栗橋 的里程 ÷ 大宮→栗橋（JR）→栃木（東武）。與 JR_East 的 via_kurihashi 同一條算式
KURIHASHI_SHARE = 26.9 / (26.9 + 31.0)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Topo:
    def __init__(self):
        self.raw = load(JSON_DIR / "topology.json")
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.raw["segments"]}
        self.id = {n: i for s in self.seg.values() for n, i in s.items()}
        self.west = {n for s in WEST for n in self.seg[s]}
        self.east = {n for s, st in self.seg.items() if s not in WEST for n in st}
        self.other = {}                        # 公司 → {整理過的站名: 對方拓樸的寫法}
        for name, path in PATHS.items():
            self.other[name] = {clean_station_name(st["name"]): st["name"]
                                for s in load(ROOT / path / "json/topology.json")["segments"] for st in s["stations"]}


def number(tx):
    return tx.split("-")[-1]                   # 同番号的另一筆（併結的另一半等）尾端有 _1、_2


def kind(text):
    t = re.split(r"[:(]", unicodedata.normalize("NFKC", text))[0].strip()
    return RENAME.get(t) or (t if t in PLAIN else f"特急{t}")


def is_ltd(typ):
    return typ.startswith("特急")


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
            if cuts and (is_ltd(mark[1]) or "大樹" in mark[1]) and mark[1] == cuts[-1][0][1]:
                # 特急、SL 途中只換番号：整班算一班。併結的另一半（1001_2）用分割後自己的番号（1101）
                if "_" in cuts[-1][0][0] and "_" not in mark[0]:
                    cuts[-1] = (mark, cuts[-1][1])
                continue
            cuts.append((mark, i if cuts else 0))
    ends = [i for _, i in cuts[1:]] + [len(m["stops"]) - 1]
    return [(no.split("_")[0], typ, [dict(s) for s in m["stops"][a:z + 1]]) for ((no, typ), a), z in zip(cuts, ends)]


def couple(items, problems):
    """併結的特急：共用區間只留主車次，另一班（駅探的番号帶 _2）從分割站開始／到併結站為止"""
    ltd = [t for t in items if is_ltd(t["type"])]
    by_dep = defaultdict(list)
    for t in ltd:
        for s in t["stops"]:
            by_dep[s["sta"], s["arr"]].append(t)
    done = set()
    for group in by_dep.values():
        for x, t in enumerate(group):
            for u in group[x + 1:]:
                pair = frozenset((id(t), id(u)))
                if t is u or pair in done:
                    continue
                done.add(pair)
                a, b = t["stops"], u["stops"]
                n = 0                              # 開頭相同的發車數 → 之後分割
                while n < min(len(a), len(b)) and a[n]["sta"] == b[n]["sta"] and a[n]["dep"] == b[n]["dep"]:
                    n += 1
                m = 0                              # 結尾相同的到達數 → 之前併結
                while m < min(len(a), len(b)) and a[-1 - m]["sta"] == b[-1 - m]["sta"] and a[-1 - m]["arr"] == b[-1 - m]["arr"]:
                    m += 1
                if n and n < min(len(a), len(b)) and a[n]["sta"] == b[n]["sta"] and a[n]["arr"] == b[n]["arr"]:
                    act = "split"                  # 分割站的發車時刻不同
                elif n > 1 and n < min(len(a), len(b)):
                    act, n = "split", n - 1        # 分割站兩班同時發車
                elif m and m < min(len(a), len(b)) and a[-1 - m]["sta"] == b[-1 - m]["sta"] and a[-1 - m]["dep"] == b[-1 - m]["dep"]:
                    act = "merge"
                elif m > 1 and m < min(len(a), len(b)):
                    act, m = "merge", m - 1
                else:
                    if n > 1 or m > 1:
                        problems["兩班特急重疊但看不出分割站", t["no"], u["no"]] += 1
                    continue
                main, sub = (t, u) if (not t["second"], len(a), t["no"]) >= (not u["second"], len(b), u["no"]) else (u, t)
                s = sub["stops"]
                at = s[n]["sta"] if act == "split" else s[-1 - m]["sta"]
                sub["stops"] = s[n:] if act == "split" else s[:len(s) - m]
                sub["links"].append((main, at, act))
                main["links"].append((sub, at, act))
                problems["併結" if act == "merge" else "分割", at, main["type"], sub["type"]] += 1


def own_segments(stops, topo, net, problems):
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

    segs = {s: st for s, st in topo.seg.items() if (s in WEST) == (net is topo.west)}
    for x, y in zip(stops, stops[1:]):
        a, b = x["sta"], y["sta"]
        pick = [s for s, st in segs.items() if a in st and b in st]
        if pick:
            add(pick[0], x, y)
            continue
        problems["交會站未停，沿拓樸找路", a, b] += 1                          # 交給 PassInterpolator
        if not segments:
            add(next(s for s, st in segs.items() if a in st), x)
        add(next(s for s, st in segs.items() if b in st), y)
    for g in segments:
        g["v"][0], g["v"][-1] = 0, 3
    return segments


def outward(stops, border_id, topo, problems):
    """從邊界站（第 0 站）往外的停靠站 → [(公司, 停靠站)]，交界站在兩段各記一次"""
    op = FIRST.get(stops[0]["sta"])
    if op is None:
        problems["邊界站不對", stops[0]["sta"], stops[1]["sta"]] += 1
        return []
    out = [(op, [stops[0]])]
    for prev, s in zip(stops, stops[1:]):
        if (op, prev["sta"]) in NEXT:
            op = NEXT[op, prev["sta"]]
            out.append((op, [prev]))
        out[-1][1].append(s)
        if op in topo.other and s["sta"] not in topo.other[op]:
            problems["對方拓樸沒有這站", op, s["sta"]] += 1
    return out


def other_segments(stops, way, topo, problems):
    """邊界站與以外的停靠站 → is_other 段。way："before"＝從外面開來、"after"＝開出去"""
    line = stops if way == "after" else stops[::-1]
    border = line[0]
    out = []
    for op, part in outward(line, topo.id[border["sta"]], topo, problems):
        if way == "before":
            part = part[::-1]
        names = topo.other.get(op, {})
        g = {"id": f"other_{op}", "s": [topo.id[p["sta"]] if p is border else names.get(p["sta"], p["sta"]) for p in part],
             "t": [x for p in part for x in (p["arr"], p["dep"])],
             "v": [0] + [1] * (len(part) - 2) + [3], "is_other": True, "system_name": op}
        if op in PATHS:
            g["system_path"] = PATHS[op]
        out.append(g)
    return out if way == "after" else out[::-1]


def kitasenju_times(day):
    """THライナー 通過 北千住 的時刻，取自 Tokyo_Metro 班表（兩邊相同，跨公司合併才接得起來）。
    → {(上野 時刻, 是否往東武): 北千住 時刻}"""
    base = ROOT / "data/Japan/Tokyo_Metro/json"
    names = {st["id"]: st["name"] for s in load(base / "topology.json")["segments"] for st in s["stations"]}
    out = {}
    for t in load(base / "timetable" / f"timetable_{day}.json"):
        for g in t["segments"]:
            n = [names.get(s) for s in g["s"]]
            if t["type"] == "THライナー" and {"上野", "北千住"} <= set(n):
                i, j = n.index("上野"), n.index("北千住")
                out[g["t"][2 * i + 1] % 1440 if i < j else g["t"][2 * i] % 1440, i < j] = g["t"][2 * j] % 1440
    return out


def add_border(stops, times, problems):
    """不停邊界站的直通車（THライナー、JR 特急）→ 插入通過點當邊界站"""
    for i in range(1, len(stops)):
        a, b = stops[i - 1], stops[i]
        pair = {a["sta"], b["sta"]}
        if pair == {"大宮", "栃木"}:
            out = b["sta"] == "大宮"
            t = round(a["dep"] + (b["arr"] - a["dep"]) * (1 - KURIHASHI_SHARE if out else KURIHASHI_SHARE))
            for s in stops[i:] if out else stops[:i]:
                s["far"] = True                 # 大宮 在野田線也有同名站
            stops.insert(i, {"sta": "栗橋", "arr": t, "dep": t, "pass": True})
            return
        if "上野" in pair and pair & {"新越谷", "せんげん台", "草加"}:
            inbound = a["sta"] == "上野"         # 從日比谷線開進東武
            key = a["dep"] % 1440 if inbound else b["arr"] % 1440
            t = next((times[key + d, inbound] for d in (0, -1, 1) if (key + d, inbound) in times), None)
            if t is None:
                problems["Metro 班表找不到通過時刻，改用估計", a["sta"], b["sta"]] += 1
                t = a["dep"] + 10 if inbound else b["arr"] - 10
            else:
                t += a["dep"] // 1440 * 1440
            stops.insert(i, {"sta": "北千住", "arr": t, "dep": t, "pass": True})
            return


def build(item, topo, ip, times, problems):
    """停靠站 → 一班車（東武區間＋他社區間）"""
    stops = item["stops"]
    add_border(stops, times, problems)
    net = topo.west if item["west"] else topo.east
    # 東武區間＝最長的一段連續自家車站（メトロ 的 池袋、霞ケ関 與東上線同名，但不會連著兩站都是）
    best, i = (0, 0), 0
    while i < len(stops):
        j = i
        while j < len(stops) and stops[j]["sta"] in net and not stops[j].get("far"):
            j += 1
        best = max(best, (j - i, -i))
        i = max(j, i + 1)
    n, lo = best[0], -best[1]
    if n < 2:
        problems["東武不到兩站", item["no"], stops[0]["sta"], stops[-1]["sta"]] += 1
        return None
    hi = lo + n - 1
    segments = own_segments(stops[lo:hi + 1], topo, net, problems)
    before = other_segments(stops[:lo + 1], "before", topo, problems) if lo else []
    after = other_segments(stops[hi:], "after", topo, problems) if hi < len(stops) - 1 else []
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
        west = r["line"] in ("東上線", "越生線")
        m = merged.setdefault(tuple((s["sta"], s["dep"] % 1440) for s in stops),
                              {"stops": stops, "marks": {}, "opday": r.get("opday", ""), "west": west})
        for d, n, typ in r["deps"]:
            mark = (number(r["tx"]), kind(typ))
            if m["marks"].setdefault((n, d % 1440), mark) != mark:
                problems["同一站兩種番号或種別", n, str(mark), str(m["marks"][n, d % 1440])] += 1
    absorb(merged, problems)
    return merged


def sl_items(merged, day):
    """SL大樹：各號的時刻取自平日、休日兩份代表日，行駛日依官網日曆 → 這份班表（平日或休日）的列車"""
    stops = {}
    for ms in merged.values():
        for m in ms.values():
            for no, typ, st in pieces(m):
                if "大樹" in typ:
                    stops.setdefault(no, st)
    off = set(load(HOLIDAYS))
    dates = defaultdict(list)
    for d, pattern in load(JSON_DIR / "sl_calendar.json").items():
        if (d in off or date.fromisoformat(d).weekday() >= 5) == (day == "holiday"):
            for typ, nos in PATTERNS.get(pattern, []):
                for no in nos:
                    dates[typ, no].append(d)
    return [{"no": no, "type": typ, "stops": [dict(s) for s in stops[no]], "links": [], "op": "irregular", "dates": ds,
             "west": False, "second": False} for (typ, no), ds in sorted(dates.items())]


def th_liners(day):
    """下行 THライナー 在東武區間只能下車，各站的時刻表不列 → 整班車取自 Tokyo_Metro 的 raw_limited.json"""
    raw = load(ROOT / "data/Japan/Tokyo_Metro/raw/raw_limited.json")[day]
    return [{"no": r["no"], "type": "THライナー", "stops": ekitan.to_stops(r["stops"], DAY_START), "links": [], "op": "daily",
             "dates": [], "west": False, "second": False}
            for r in raw if r["type"] == "THライナー" and clean_station_name(r["stops"][-1][0]) in ("久喜", "南栗橋")]


def main():
    topo = Topo()
    raw = load(RAW_DIR / "raw_timetable.json")
    ip = PassInterpolator(topo.raw)
    problems = Counter()
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    with_terminal([r for rs in raw.values() for r in rs], problems)
    everything = {day: gather(records, problems) for day, records in raw.items()}
    for day, records in raw.items():
        merged = everything[day]
        items, special, changed = [], Counter(), Counter()
        for m in merged.values():
            op, dates = ekitan.classify_operation(m["opday"])
            if m["opday"]:
                special[m["opday"], op] += 1
            prev = None
            for no, typ, stops in pieces(m):
                if "大樹" in typ:
                    continue                       # 見 sl_items
                t = {"no": no, "type": typ, "stops": stops, "links": [], "op": op, "dates": dates, "west": m["west"],
                     "second": any(n.endswith("_2") for n, _ in m["marks"].values())}
                if prev:
                    prev["links"].append((t, stops[0]["sta"], "direct"))
                    t["links"].append((prev, stops[0]["sta"], "direct"))
                    changed[stops[0]["sta"], prev["type"], typ] += 1
                items.append(t)
                prev = t
        couple(items, problems)
        items += sl_items(everything, day) + th_liners(day)

        result, times = [], kitasenju_times(day)
        for t in items:
            train = t["train"] = build(t, topo, ip, times, problems)
            if train is None:
                continue
            if t["op"] == "irregular":
                train["operation"], train["dates"] = "irregular", t["dates"]
            elif t["op"] == "except":
                train["exclude_dates"] = t["dates"]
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
            print("  運転日", *k, n)
    for k, n in problems.most_common(60):
        print("  ⚠️", *k, n)
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
