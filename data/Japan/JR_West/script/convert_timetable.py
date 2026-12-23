#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json＋raw_dates.json（駅探）→ timetable_weekday/holiday.json

逐日掃描得到每班車實際行駛的日期；以下步驟對每一種「當天行駛組合」各做一次再合併成行駛日，
某天沒開的車才不會影響其他天的換號／併結判斷。

把駅探資料整理成 convert_jrwest.py 的輸入格式再交給它派段（今宮・久宝寺・幡生 等轉線處理都在那裡）：
  1. 各站時刻完全相同的多筆（跨線各列一次）合併；車次不同的依舊資料的換號站或路線範圍切開，接成直通。
  2. A 的尾段＝B 的頭段（環狀線一筆列好幾圈、大和路快速進環狀線後換號）→ 重疊歸 B，A 在 B 起點結束並直通 B。
  3. 其餘同站同時刻的重疊＝併結：主車保留全程，另一班只留獨走段（和舊資料相同的表示法）。
  4. 途中變更種別的車切成多段直通。

用法：py data/Japan/JR_West/script/convert_timetable.py，之後執行 patch_ir_through.py
"""
import re
import sys
import json
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / "tools"))
sys.path.insert(0, str(HERE))
import ekitan            # noqa: E402
import convert_jrwest    # noqa: E402

JSON_DIR = HERE.parent / "json"
# 由 patch_ir_through.py 另行加入（實際行駛日來自逐日掃描）
SKIP_TYPES = {"花嫁のれん", "ベル・モンターニュ・エ・メール(べるもんた)", "ベル・モンターニュ・エ・メールべるもんた"}
MIN_SHARED = 3           # 連續幾個站間時刻相同才算同一列車（複線並走偶爾會同分）
SUB_TYPES = ("紀州路快速", "まいづる", "寝台特急サンライズ瀬戸")     # 併結時只留獨走段的一方
TYPE_ALIAS = {           # 駅探只給愛稱、無法從 train_color 推出種別的列車
    "ＳＬ／ＤＬ津和野稲成号": "快速津和野稲成号",
    "みなとライナー": "快速みなとライナー",
    "ラ・マルことひら": "快速ラ・マルことひら",
}
LINE_SEGS = {            # 駅探路線名 → 拓樸 segment（列車換號切點用）
    "東海道本線": ("biwako_line", "jr_kyoto_line", "jr_kobe_line"),
    "山陽本線": ("sanyo_main_line", "jr_kobe_line"),
    "関西本線": ("kansai_main_line", "yamatoji_line"),
    "山陰本線": ("sanin_main_line", "sagano_line"),
}


# ------------------------------------------------------------ 種別
def norm_type(s, known):
    s = re.sub(r"[（）()]", "", s or "普通").strip()
    if s in TYPE_ALIAS:
        return TYPE_ALIAS[s]
    s = re.sub(r"^[A-ZＡ-Ｚ](?![A-ZＡ-Ｚ])", "", s)          # Ｑ/Ａ/Ｒ… 是有料座席記號
    if s.startswith("ＷＥＳＴ"):
        return "特急銀河"
    # 「京橋から快速」「大阪から大和路快速」「関空快速大阪から各駅停車」「直通快速環状線内各駅停車」
    s = re.sub(r"^.+?から(?!各駅)", "", s)
    s = re.sub(r"(?<=快速)(.+から|環状線内)各駅停車$", "", s)
    s = re.sub(r"・紀州路快速$", "", s)
    if s == "ｅｔＳＥＴＯｒａ":
        return "快速ｅｔｒａ"                                # setting.json 既有的標籤
    if s.startswith("サンライズ"):
        s = "寝台特急" + s
    for k in (s, "特急" + s, "快速" + s):
        if k in known:
            return k
    return s if re.search(r"快速|特急|急行|ライナー|普通|バス", s) else "特急" + s


HOLS = {date.fromisoformat(d) for d in json.load(open(ekitan.HOLIDAYS_JSON, encoding="utf-8"))}


# ------------------------------------------------------------ 列車整理
def old_breaks():
    """舊資料的（前車次, 後車次）→ 換號站。沒有舊檔時只靠路線範圍判斷。"""
    out = defaultdict(set)
    p = JSON_DIR / "data_new.json"
    for t in json.load(open(p, encoding="utf-8")) if p.exists() else []:
        if t.get("直通運転"):
            out[(t["列車番号"], t["直通運転"])].add(ekitan.clean_station_name(t["data"][-1]["sta"]))
    return out


class Train:
    def __init__(self, no, typ, stops):
        self.no, self.typ, self.stops = no, typ, stops
        self.direct = None         # 直通的後車
        self.couples = []          # [(對方, 交會站)]

    def hops(self):
        return [(a["sta"], a["dep"] % 1440, b["sta"], b["arr"] % 1440) for a, b in zip(self.stops, self.stops[1:])]


def split_numbers(group, stops, breaks, seg_names, rep):
    """同一時刻表有多個車次 → [(no, 起索引, 訖索引)]。"""
    nos = sorted({t["no"] for t in group})
    if len(nos) == 1:
        return [(nos[0], 0, len(stops) - 1)]
    names = [s["sta"] for s in stops]
    if len(nos) == 2:
        for x, y in (nos, nos[::-1]):
            b = [i for i in range(1, len(names) - 1) if names[i] in breaks.get((x, y), ())]
            if b:
                rep["換號：依舊資料"] += 1
                return [(x, 0, b[0]), (y, b[0], len(stops) - 1)]
    cover = {n: set() for n in nos}
    for t in group:
        ln = t["line"].replace("ＪＲ", "")
        for st in seg_names.get(ln, ()):
            cover[t["no"]].add(st)
    own = [{n for n in nos if a in cover[n] and b in cover[n]} for a, b in zip(names, names[1:])]
    runs = []
    for i, o in enumerate(own):
        if len(o) == 1:
            n = next(iter(o))
            if not runs or runs[-1][0] != n:
                runs.append([n, i])
    if len(runs) == len(nos) and len({r[0] for r in runs}) == len(nos):
        rep["換號：依路線"] += 1
        cut = [0] + [r[1] for r in runs[1:]] + [len(stops) - 1]
        return [(r[0], cut[i], cut[i + 1]) for i, r in enumerate(runs)]
    rep["換號：無法判定切點（用單一車次）"] += 1
    first = [n for n in nos if any(k[0] == n for k in breaks)]
    return [((first or nos)[0], 0, len(stops) - 1)]


def build_day(raw, breaks, seg_names, known, rep):
    trains = []
    for group in ekitan.same_timeline(sorted(raw, key=lambda t: t["tx"])):
        stops = ekitan.to_stops(group[0]["stops"])
        if len(stops) < 2 or ekitan.clean_station_name(group[0]["type"]) in SKIP_TYPES or \
                any(k in group[0]["type"] for k in ("べるもんた", "花嫁のれん")):
            continue
        cuts = split_numbers(group, stops, breaks, seg_names, rep)
        # 每個發車站的種別（只有途中變更的車保留 labels）
        lab = {}
        for t in group:
            lab.update({int(k): norm_type(v, known) for k, v in t.get("labels", {}).items()})
        base = norm_type(group[0]["type"], known)
        prev = None
        for no, a, z in cuts:
            cur, start = None, a
            parts = []
            for i in range(a, z):
                ty = lab.get(stops[i]["dep"] % 1440)
                if ty and cur and ty != cur:
                    parts.append((cur, start, i))
                    start = i
                cur = ty or cur
            parts.append((cur or base, start, z))
            for ty, i, j in parts:
                tr = Train(no, ty, [dict(s) for s in stops[i:j + 1]])
                if prev:
                    prev.direct = tr
                prev = tr
                trains.append(tr)
    return resolve_overlap(trains, rep)


def shared_runs(trains):
    """→ [(A, B, A 起索引, B 起索引, 站間數)]，連續且時刻相同的最長一段。"""
    idx = defaultdict(list)
    for t in trains:
        for i, h in enumerate(t.hops()):
            idx[h].append((t, i))
    pairs = defaultdict(list)
    for v in idx.values():
        for k, (a, i) in enumerate(v):
            for b, j in v[k + 1:]:
                if a is not b:
                    pairs[(id(a), id(b))].append((a, b, i, j))
    out = []
    for v in pairs.values():
        v.sort(key=lambda x: x[2])
        best = run = None
        for a, b, i, j in v:
            if run and i == run[2] + run[4] and j == run[3] + run[4]:
                run[4] += 1
            else:
                run = [a, b, i, j, 1]
            if best is None or run[4] > best[4]:
                best = run
        a, b, i, j, n = best
        if (n >= MIN_SHARED or n in (len(a.stops) - 1, len(b.stops) - 1)):
            out.append(tuple(best))
    return out


def resolve_overlap(trains, rep):
    # 2. A 尾＝B 頭 → A 在 B 起點結束，直通 B
    cut = {}
    dead = set()
    for a, b, i, j, n in shared_runs(trains):
        for x, y, p, q in ((a, b, i, j), (b, a, j, i)):
            tail, head = p + n == len(x.stops) - 1, q == 0
            if tail and head and p > 0:
                if id(x) not in cut or p < cut[id(x)][1]:
                    cut[id(x)] = (x, p, y)
                break
        else:
            la, lb = len(a.stops) - 1, len(b.stops) - 1
            if n == la or n == lb:
                small = a if n == la and (la < lb or a.no > b.no) else b
                dead.add(id(small))
    for x, p, y in cut.values():
        if id(x) in dead:
            continue
        x.stops, x.direct = x.stops[:p + 1], y
        rep["換號：重疊尾段歸後車"] += 1
    rep["完全被涵蓋的重複列車"] += len(dead)
    for t in trains:
        if t.direct and id(t.direct) in dead:
            t.direct = None
    trains = [t for t in trains if id(t) not in dead]

    # 3. 併結
    done = set()
    for a, b, i, j, n in sorted(shared_runs(trains), key=lambda x: -x[4]):
        if n < MIN_SHARED or id(a) in done or id(b) in done:
            continue
        main, sub, m, s = (a, b, i, j)
        if (a.typ.removeprefix("特急") in SUB_TYPES, len(b.stops)) > (b.typ.removeprefix("特急") in SUB_TYPES, len(a.stops)):
            main, sub, m, s = b, a, j, i
        head, tail = s == 0, s + n == len(sub.stops) - 1
        if head == tail:
            rep["併結：兩端皆獨走，不裁切"] += 1
            continue
        if head:                                   # 一起出發 → 在 s+n 分割
            junction, sub.stops = sub.stops[n]["sta"], sub.stops[n:]
        else:                                      # 途中併入
            junction, sub.stops = sub.stops[s]["sta"], sub.stops[:s + 1]
            sub.direct = None
        if len(sub.stops) < 2:
            continue
        done.add(id(sub))
        main.couples.append((sub, junction))
        rep[f"併結：{main.typ}＋{sub.typ}"] += 1
    return trains


_CTX = {}


def _init(ctx):
    _CTX.update(ctx)


def _run_day(trains):
    """某一天實際行駛的列車 → ([(簽名, 車次, 種別, 停靠)], {簽名: 直通簽名}, {簽名: [(對方簽名, 站)]}, 統計)。"""
    rep = Counter()
    out = build_day(trains, _CTX["breaks"], _CTX["seg_names"], _CTX["known"], rep)
    sig = {id(t): json.dumps([t.no, t.typ, [[s["sta"], s["arr"], s["dep"]] for s in t.stops]], ensure_ascii=False)
           for t in out}
    return ([(sig[id(t)], t.no, t.typ, t.stops) for t in out],
            {sig[id(t)]: sig[id(t.direct)] for t in out if t.direct and id(t.direct) in sig},
            {sig[id(t)]: [(sig[id(p)], j) for p, j in t.couples if id(p) in sig] for t in out if t.couples},
            rep)


def fix_overnight(t, bits, dates):
    """跨夜車（銀河・サンライズ）若只在午夜後的站被掃到，日期會晚一天 → 依運転日文字改回始發日。"""
    if not re.fullmatch(r"(\d+月[\d・〜月日]+)運転", t["opday"]):
        return bits
    want = {d.isoformat() for d in ekitan._explicit(t["opday"][:-2])}
    exp = "".join("1" if d in want else "0" for d in dates)
    return exp if exp != bits and exp[:-1] == bits[1:] else bits


def load_dated():
    """→ (日期清單, {日期: 當天行駛的 raw 列車}, 休日集合)。"""
    by_day, holidays = defaultdict(list), {d.isoformat() for d in HOLS}
    dates = None
    for raw_name, dates_name in (("raw_timetable.json", "raw_dates.json"), ("raw_extra.json", "raw_extra_dates.json")):
        raw = json.load(open(JSON_DIR / raw_name, encoding="utf-8"))
        dated = json.load(open(JSON_DIR / dates_name, encoding="utf-8"))
        dates = dates or dated["dates"]
        assert dates == dated["dates"], "兩份逐日掃描的日期範圍不同，請重跑 timetable.py --dates-only"
        extra = {t["tx"]: t for t in dated["extra"]}
        maps = {d: {t["tx"]: t for t in raw[d]} for d in raw}
        runs = {}
        for tx, bits in dated["run"].items():
            t = maps["weekday"].get(tx) or maps["holiday"].get(tx) or extra[tx]
            runs[tx] = fix_overnight(t, bits, dates)
        for i, d in enumerate(dates):
            hol = date.fromisoformat(d).weekday() >= 5 or d in holidays
            a, b = (maps["holiday"], maps["weekday"]) if hol else (maps["weekday"], maps["holiday"])
            for tx, bits in runs.items():
                if bits[i] == "1":
                    t = a.get(tx) or b.get(tx) or extra[tx]
                    # 5032Mh＝5032M；運転日文字已由逐日掃描取代
                    by_day[d].append({**t, "no": re.sub(r"(?<=[A-Z])[a-z]$", "", t["no"]), "opday": ""})
    return dates, by_day, {d for d in dates if date.fromisoformat(d).weekday() >= 5 or d in holidays}


def main():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    setting = json.load(open(JSON_DIR / "setting.json", encoding="utf-8"))
    known = {k for g in setting["train_color"].values() for k in g}
    clean = ekitan.clean_station_name
    seg_sts = {g["id"]: [clean(s["name"]) for s in g["stations"]] for g in topo["segments"]}
    seg_names = defaultdict(set)
    for g in topo["segments"]:
        seg_names[g["name"]].update(seg_sts[g["id"]])
    for ln, ids in LINE_SEGS.items():
        for i in ids:
            seg_names[ln].update(seg_sts.get(i, ()))
    ctx = {"breaks": dict(old_breaks()), "seg_names": dict(seg_names), "known": known}

    dates, by_day, hol = load_dated()
    # 行駛列車完全相同的日子只算一次
    groups = defaultdict(list)
    for d in dates:
        groups[frozenset((t["tx"], len(t["stops"]), str(t["stops"][0])) for t in by_day[d])].append(d)
    days = list(groups.values())
    print(f"📅 {len(dates)} 天 → {len(days)} 種行駛組合", flush=True)

    # 每種組合各自推算換號／併結，再把相同結果合併成行駛日
    merged, direct, couples = {}, defaultdict(Counter), defaultdict(Counter)
    with ProcessPoolExecutor(4, initializer=_init, initargs=(ctx,)) as ex:
        for ds, (trains, dirs, cps, rep) in zip(days, ex.map(_run_day, [by_day[ds[0]] for ds in days])):
            print(f"  {ds[0]} 等 {len(ds)} 天：{len(trains)} 班｜無法判定換號點 "
                  f"{rep['換號：無法判定切點（用單一車次）']}", flush=True)
            for s, no, typ, stops in trains:
                merged.setdefault(s, (no, typ, stops, set()))[3].update(ds)
            for s, p in dirs.items():
                direct[s][p] += len(ds)
            for s, ps in cps.items():
                for p in ps:
                    couples[s][p] += len(ds)

    # 平日檔（平日日期）與休日檔（週末＋國定假日）各自決定行駛日，與前端讀檔方式一致
    records, used, uid = [], Counter(), {}
    order = sorted(merged, key=lambda s: -len(merged[s][3]))        # 最常開的版本拿到乾淨的編號
    dup = {}
    for s in order:
        no, _, stops, _ = merged[s]
        used[(no, stops[0]["sta"])] += 1
        n = used[(no, stops[0]["sta"])]
        dup[s] = "" if n == 1 else f"_{stops[0]['dep']}_{n}"
        uid[s] = f"u{len(uid)}"
    for day in ("weekday", "holiday"):
        pool = [d for d in dates if (d in hol) == (day == "holiday")]
        for s in order:
            no, typ, stops, run = merged[s]
            on, off = [d for d in pool if d in run], [d for d in pool if d not in run]
            if not on:
                continue
            if len(off) < len(on):
                op = (day, [], off)
            else:
                op = ("irregular", on, [])
            records.append({
                "列車番号": no, "列車種別": typ, "列車名": "", "運転日": "",
                "data": [{"sta": x["sta"], "arr": x["arr"], "dep": x["dep"]} for x in stops],
                "_op": op, "_file": day, "_uid": f"{day}:{uid[s]}", "_dup": dup[s],
                "_direct": [f"{day}:{uid[p]}" for p, _ in direct[s].most_common()],
                "_couples": [(f"{day}:{uid[p]}", j) for (p, j), _ in couples[s].most_common()]})
    convert_jrwest.main(records)


if __name__ == "__main__":
    main()
