#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json（駅探）→ timetable_weekday/holiday.json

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
import unicodedata
from collections import defaultdict, Counter
from datetime import date, timedelta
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
LINE_SEGS = {            # 駅探路線名 → 拓樸 segment（列車換號切點用）
    "東海道本線": ("biwako_line", "jr_kyoto_line", "jr_kobe_line"),
    "山陽本線": ("sanyo_main_line", "jr_kobe_line"),
    "関西本線": ("kansai_main_line", "yamatoji_line"),
    "山陰本線": ("sanin_main_line", "sagano_line"),
}


# ------------------------------------------------------------ 種別・運転日
def norm_type(s, known):
    s = re.sub(r"[（）()]", "", s or "普通").strip()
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
DAYS_AHEAD = [ekitan.TODAY + timedelta(days=i) for i in range((ekitan.PUBLISHED_UNTIL - ekitan.TODAY).days + 1)]


def _match_wd(spec, d):
    off = d.weekday() == 6 or d in HOLS
    return ("休日" in spec and off) or ("平日" in spec and not off and d.weekday() < 5) \
        or any(c in spec.replace("休日", "").replace("平日", "").replace("曜日", "").replace("日曜", "◎")
               and d.weekday() == i for i, c in enumerate("月火水木金土◎"))


def _clause(cl):
    """一個子句 → 今天起的日期集合。"""
    no_weekend = "除く、土曜・休日" in cl or "除く,土曜・休日" in cl
    cl = re.sub(r"[<＜].*?[>＞]", "", cl)
    m = re.match(r"(\d.*?日(?:まで)?)?の?((?:[月火水木金土日・]+曜|休日|土曜|平日|・)+|毎日)?$", cl)
    span, wd = (m.group(1), m.group(2)) if m else (cl, None)
    if span:
        u = re.fullmatch(r"(\d+)月(\d+)日まで", span)
        days = {d for d in DAYS_AHEAD if d <= ekitan._ymd(int(u[1]), int(u[2]))} if u else ekitan._explicit(span)
    else:
        days = set(DAYS_AHEAD)
    if wd and wd != "毎日":
        days = {d for d in days if _match_wd(wd, d)}
    return {d for d in days if not (no_weekend and _match_wd("土曜・休日", d))}


def parse_op(text):
    """運転日 → None（該檔每天）| ("irregular"|"except", [日期])。"""
    t = unicodedata.normalize("NFKC", text or "").replace("~", "〜").strip()
    if not t or t in ("土曜・休日運転", "平日運転", "毎日運転"):
        return None
    m = re.match(r"([月火水木金土日])曜(運休|運転)(?:・但し、休日の場合(?:と(.+))?は(?:運転|運休))?$", t)
    if m:
        keep = ekitan._explicit(m.group(3)) if m.group(3) else set()
        rev = "但し" in t
        ds = {d for d in DAYS_AHEAD if d.weekday() == "月火水木金土日".index(m.group(1))
              and not (rev and (d in HOLS or d in keep))}
    else:
        ds = set()
        # 「土曜・休日と12月…」的「と」分句；日期條件「〜までの」不受影響
        for cl in re.sub(r"(運転|運休)$", "", t).split("と"):
            # 「6日までの土曜・休日」：span 用「まで」、wd 用後半
            u = re.match(r"(\d+月\d+日まで)の(.+)$", cl)
            ds |= {d for d in _clause(u.group(1)) if _match_wd(u.group(2), d)} if u else _clause(cl)
    out = sorted(d.isoformat() for d in ds if d in set(DAYS_AHEAD))
    if (m.group(2) == "運休") if m else t.endswith("運休"):
        return ("except", out) if out else None
    return "irregular", out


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
    def __init__(self, no, typ, stops, op):
        self.no, self.typ, self.stops, self.op = no, typ, stops, op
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
        op = parse_op(group[0]["opday"])
        if op and op[0] == "irregular" and not op[1]:
            rep["運轉期間已過"] += 1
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
                tr = Train(no, ty, [dict(s) for s in stops[i:j + 1]], op)
                if prev:
                    prev.direct = tr
                prev = tr
                trains.append(tr)
    return resolve_overlap(trains, rep)


def op_overlap(a, b):
    """兩班車是否可能同日行駛。"""
    if a.op == b.op or not a.op or not b.op:
        return True
    if a.op[0] == b.op[0] == "irregular":
        return bool(set(a.op[1]) & set(b.op[1]))
    if {a.op[0], b.op[0]} == {"irregular", "except"}:
        i, e = (a, b) if a.op[0] == "irregular" else (b, a)
        return bool(set(i.op[1]) - set(e.op[1]))
    return True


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
        if (n >= MIN_SHARED or n in (len(a.stops) - 1, len(b.stops) - 1)) and op_overlap(a, b):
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
    raw = json.load(open(JSON_DIR / "raw_timetable.json", encoding="utf-8"))
    for day, trains in json.load(open(JSON_DIR / "raw_extra.json", encoding="utf-8")).items():
        raw[day] += trains
    for t in (t for trains in raw.values() for t in trains):
        t["no"] = re.sub(r"(?<=[A-Z])[a-z]$", "", t["no"])       # 5032Mh＝5032M
    breaks = old_breaks()

    # 兩份清單內容相同的列車合成 daily，其餘分 weekday / holiday
    merged = {}
    for day, trains in raw.items():
        rep = Counter()
        day_trains = build_day(trains, breaks, seg_names, known, rep)
        print(f"  {day}: {len(trains)} 筆 → {len(day_trains)} 班")
        for k, n in rep.most_common():
            print(f"     {k}: {n}")
        sig = {}
        for t in day_trains:
            sig[id(t)] = json.dumps([t.no, t.typ, t.op, [[s["sta"], s["arr"], s["dep"]] for s in t.stops]],
                                    ensure_ascii=False)
        for t in day_trains:
            r = merged.setdefault(sig[id(t)], {"t": t, "days": set(), "direct": {}, "couples": {}})
            r["days"].add(day)
            if t.direct:
                r["direct"][day] = sig[id(t.direct)]
            r["couples"][day] = [(sig[id(p)], j) for p, j in t.couples]

    id_of = {}
    records = []
    used = Counter()
    for s, r in merged.items():
        t = r["t"]
        # 臨時車兩檔都放，由 dates 決定哪天顯示
        wd, we = "weekday" in r["days"], "holiday" in r["days"]
        op_type, dates, excl = "daily" if wd and we else "weekday" if wd else "holiday", [], []
        if t.op and t.op[0] == "irregular":
            op_type, dates = "irregular", t.op[1]
        elif t.op:
            excl = t.op[1]
        k = (t.no, t.stops[0]["sta"])
        used[k] += 1
        id_of[s] = uid = f"u{len(id_of)}"
        records.append({
            "列車番号": t.no, "列車種別": t.typ, "列車名": "", "運転日": "",
            "data": [{"sta": x["sta"], "arr": x["arr"], "dep": x["dep"]} for x in t.stops],
            "_op": (op_type, dates, excl), "_uid": uid,
            "_dup": f"_{t.stops[0]['dep']}{'' if used[k] == 2 else used[k]}" if used[k] > 1 else ""})
    for rec, r in zip(records, merged.values()):
        rec["_direct"] = sorted({id_of[x] for x in r["direct"].values()})
        rec["_couples"] = sorted({(id_of[x], j) for v in r["couples"].values() for x, j in v})
    convert_jrwest.main(records)


if __name__ == "__main__":
    main()
