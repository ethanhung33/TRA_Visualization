#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json（PDF 逐欄）→ timetable_weekday/holiday.json

一班跨線列車會散在多個 PDF（例：急行 豊川稲荷→新鵜沼 在 TK・NH・IY），步驟：
1. 合併：同番号**且**在共用站時刻吻合的欄位才是同一班（同番号在不同線會重複使用）。
2. 種別変更（記事「神宮前から準急」）：切成數段，以 coupled_with direct 相接。
3. 併結（註腳「※1津島で760列車に併結」）：coupled_with merge。
4. 地下鉄鶴舞線・上飯田線（平安通–上飯田）直通區間 → is_other；全程在地下鐵內的班次略過。
5. 對帳：官方「始発／終着」時刻、各頁標示種別、路徑相鄰性，不符即列出。
"""
import re
import sys
import json
from pathlib import Path
from collections import defaultdict, Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from jp_station_name import clean_station_name    # noqa: E402
from interpolate_passes import PassInterpolator   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
TYPES = {"μS": "ミュースカイ", "μＳ": "ミュースカイ", "快特": "快速特急", "快急": "快速急行", "": "普通"}
SUBWAY = "名古屋市営地下鉄"
ALIAS = {"名古屋": "名鉄名古屋", "一宮": "名鉄一宮", "岐阜": "名鉄岐阜"}   # 記事欄用的略稱


def hhmm(t):
    if not re.fullmatch(r"\d{3,4}", t or ""):
        return None
    m = int(t[:-2]) * 60 + int(t[-2:])
    return m + 1440 if m < 180 else m


class System:
    def __init__(self, topo):
        self.id, self.name, self.edge = {}, {}, {}
        for seg in topo["segments"]:
            sts = seg["stations"]
            for s in sts:
                self.id[s["name"]] = s["id"]
                self.name[s["id"]] = s["name"]
            for a, b in zip(sts, sts[1:]):
                d = abs(b["km"] - a["km"])
                self.edge[(a["name"], b["name"])] = self.edge[(b["name"], a["name"])] = (seg["id"], d)
        names = sorted(set(self.id) | set(ALIAS), key=len, reverse=True)
        self.change_re = re.compile("(" + "|".join(map(re.escape, names)) + ")から(普通|準急|急行|快急|特急|快特)")


def join_columns(cols):
    """同番号的欄位 → 依「共用站時刻有交集」分群，每群是一班車。"""
    groups = []
    for c in cols:
        times = {s[0]: {s[1], s[2]} for s in c["stops"] if s[1] is not None}
        hit = [g for g in groups if any(times[k] & g["t"][k] for k in times.keys() & g["t"].keys())]
        g = {"cols": [c], "t": defaultdict(set, {k: set(v) for k, v in times.items()})}
        for h in hit:
            g["cols"] += h["cols"]
            for k, v in h["t"].items():
                g["t"][k] |= v
            groups.remove(h)
        groups.append(g)
    return [sorted(g["cols"], key=lambda c: c["stops"][0][1]) for g in groups]


def merge_sequence(cols, warn):
    """多欄的站序聯集（各欄都是同一路徑的片段）→ [[站, arr, dep]]，通過站時刻 None。"""
    succ, times, first = defaultdict(set), defaultdict(list), {}
    for c in cols:
        names = [s[0] for s in c["stops"]]
        for a, b in zip(names, names[1:]):
            succ[a].add(b)
        for n, a, d in c["stops"]:
            first.setdefault(n, len(first))
            if a is not None:
                times[n].append((a, d))
    indeg = Counter(b for bs in succ.values() for b in bs)
    ready, out = [n for n in first if not indeg[n]], []
    while ready:
        ready.sort(key=lambda n: (times[n][0][0] if times[n] else -1, first[n]))
        n = ready.pop(0)
        out.append([n, min(a for a, _ in times[n]), max(d for _, d in times[n])] if times[n] else [n, None, None])
        for b in succ[n]:
            indeg[b] -= 1
            if not indeg[b]:
                ready.append(b)
    if len(out) != len(first):
        warn["站序矛盾"].append(f"{cols[0]['no']} {[c['src'] for c in cols]}")
    last = -1
    for n, a, d in out:
        if a is not None:
            if a < last or d < a:
                warn["時刻倒流"].append(f"{cols[0]['no']} {n} {a} < {last} {[c['src'] for c in cols]}")
            last = d
    return out


def fill_pass_times(seq, sy, warn, no):
    """通過站依里程內插；相鄰兩站必須在拓樸（或地下鐵）上相鄰。"""
    i = 0
    while i < len(seq) - 1:
        j = i + 1
        while seq[j][1] is None:
            j += 1
        leg = [sy.edge.get((seq[k][0], seq[k + 1][0])) for k in range(i, j)]
        both_other = [seq[k][0] not in sy.id or seq[k + 1][0] not in sy.id for k in range(i, j)]
        for k, (e, o) in enumerate(zip(leg, both_other)):
            if e is None and not o:
                warn["拓樸上不相鄰"].append(f"{seq[i + k][0]}→{seq[i + k + 1][0]} ({no})")
        dist = [e[1] if e else 1.0 for e in leg]
        t0, t1, cum = seq[i][2], seq[j][1], 0.0
        for k in range(1, j - i):
            cum += dist[k - 1]
            seq[i + k] = [seq[i + k][0]] + [round(t0 + (t1 - t0) * cum / sum(dist), 2)] * 2 + [2]
        i = j
    return [s if len(s) == 4 else s + [1] for s in seq]


def build_segments(seq, sy):
    """[[站, arr, dep, v]] → segments（依相鄰邊所屬路線切段；地下鐵區間為 is_other）。"""
    runs = []
    for a, b in zip(seq, seq[1:]):
        e = sy.edge.get((a[0], b[0]))
        sid = e[0] if e else "nagoya_subway"
        if runs and runs[-1][0] == sid:
            runs[-1][1].append(b)
        else:
            runs.append((sid, [a, b]))
    segs = []
    for sid, pts in runs:
        v = [2 if p[3] == 2 else 1 for p in pts]
        v[0], v[-1] = (v[0] if v[0] == 2 else 0), (v[-1] if v[-1] == 2 else 3)
        seg = {"id": sid, "s": [sy.id.get(p[0], p[0]) for p in pts],
               "t": [t for p in pts for t in p[1:3]], "v": v}
        if sid == "nagoya_subway":
            seg.update(is_other=True, system_name=SUBWAY)
        segs.append(seg)
    return segs


def convert_day(raw, topo, label):
    sy, warn = System(topo), defaultdict(list)
    for c in raw:
        for s in c["stops"]:
            s[0] = clean_station_name(s[0])
        c["irregular"] = c["no"].startswith("*") or "不定期" in c["note"]
        c["no"] = c["no"].lstrip("*")
        c["type"] = TYPES.get(c["type"], c["type"])

    by_no = defaultdict(list)
    for i, c in enumerate(raw):
        by_no[c["no"] or f"番号なし|{i}"].append(c)

    trains, merges, used, skipped, blank, n_term = [], [], set(), 0, 0, 0
    open_start, open_end = [], []      # 途中換番号：始発／終着與本身端點不符的班次
    for no, cols_all in by_no.items():
        for cols in join_columns(cols_all):
            seq = merge_sequence(cols, warn)
            merge = next((c["merge"] for c in cols if c.get("merge")), None)
            # 對帳：始発／終着（終着欄可能黏到下方記事的首行，只取開頭數字）
            miss_o = miss_t = None
            for c in cols:
                m = re.search(r"(\d{3,4})$", c["origin"])
                if m and hhmm(m.group(1)) != seq[0][2]:
                    miss_o = (hhmm(m.group(1)), f"{no} {c['src']} {c['origin']} ≠ {seq[0]}")
                m = re.match(r"\d{3,4}", c["terminal"])
                n_term += bool(m)
                if m and hhmm(m.group()) != seq[-1][1] and not merge:
                    miss_t = (hhmm(m.group()), f"{no} {c['src']} {c['terminal']} ≠ {seq[-1]}")
            # 種別変更
            pos = {s[0]: i for i, s in enumerate(seq)}
            changes = {}
            for c in cols:
                for sta, ty in sy.change_re.findall(c["note"]):
                    sta = ALIAS.get(sta, sta)
                    if sta not in pos:
                        warn["変更站不在路徑"].append(f"{no} {sta}から{ty} {c['src']}")
                    elif 0 < pos[sta] < len(seq) - 1:
                        changes[pos[sta]] = TYPES.get(ty, ty)
            ty, cuts = cols[0]["type"], []
            for i in sorted(changes):
                if changes[i] != ty:
                    cuts.append((i, changes[i]))
                    ty = changes[i]
            for c in cols[1:]:
                i = pos[c["stops"][0][0]]
                want = [cols[0]["type"]] + [t for k, t in cuts if k <= i]
                if c["type"] != want[-1]:
                    warn["種別不符"].append(f"{no} {c['src']} {c['type']} ≠ {want[-1]}（{cols[0]['src']} {c['note']}）")

            seq = fill_pass_times(seq, sy, warn, no)
            if not any(sy.edge.get((a[0], b[0])) for a, b in zip(seq, seq[1:])):
                skipped += 1                       # 全程在地下鐵內
                continue
            if no.startswith("番号なし"):
                blank += 1
                key = f"番号なし|{blank}"
            else:
                key = no if no not in used else f"{no}|{sy.id.get(seq[0][0], seq[0][0])}"
            if key in used:
                warn["id 重複"].append(key)
            used.add(key)

            bounds = [0] + [i for i, _ in cuts] + [len(seq) - 1]
            types = [cols[0]["type"]] + [t for _, t in cuts]
            pieces = []
            for k, ty in enumerate(types):
                part = [list(p) for p in seq[bounds[k]:bounds[k + 1] + 1]]
                if k:                              # 交接站：前段只到、後段只發
                    part[0][1] = part[0][2]
                if k < len(types) - 1:
                    part[-1][2] = part[-1][1]
                if any(c["irregular"] for c in cols):
                    ty = f"{ty}（不定期）"
                pid = key if k == 0 else f"{key}{'' if '|' in key else '|'}_{k + 1}"
                pieces.append({"no": pid, "type": ty, "segments": build_segments(part, sy)})
            for a, b, i in zip(pieces, pieces[1:], bounds[1:]):
                a["coupled_with"] = [{"train_id": b["no"], "station_id": sy.id[seq[i][0]], "action": "direct"}]
            trains += pieces
            ends = (seq[0], seq[-1])
            if miss_o:
                open_start.append((pieces[0], ends, *miss_o))
            if miss_t:
                open_end.append((pieces[-1], ends, *miss_t))
            if merge:
                merges.append((pieces[-1], clean_station_name(merge[0]), merge[1]))

    # 途中換番号（津島 6784→783）：前車終點＝後車起點、且互相寫著對方的始発／終着時刻
    for a in list(open_end):
        for b in list(open_start):
            if a[1][1][0] == b[1][0][0] and a[2] == b[1][1][1] and b[2] == a[1][0][2]:
                a[0].setdefault("coupled_with", []).append(
                    {"train_id": b[0]["no"], "station_id": sy.id[b[1][0][0]], "action": "direct"})
                print(f"   ↪ {label} 換番号直通 {a[0]['no']} → {b[0]['no']} @{b[1][0][0]}")
                open_end.remove(a)
                open_start.remove(b)
                break
    warn["始発不符"] += [x[3] for x in open_start]
    warn["終着不符"] += [x[3] for x in open_end]

    by_id = defaultdict(list)
    for t in trains:
        by_id[t["no"].split("|")[0]].append(t)
    for t, sta, partner in merges:
        sid = sy.id[sta]
        if t["segments"][-1]["s"][-1] != sid:
            warn["併結站不是終點"].append(f"{t['no']} {sta}")
        cand = [p for p in by_id[partner] if any(sid in g["s"] for g in p["segments"])]
        arr = t["segments"][-1]["t"][-1]

        def dep(p):
            return max(g["t"][2 * i + 1] for g in p["segments"] for i, x in enumerate(g["s"]) if x == sid)
        cand = [p for p in cand if 0 <= dep(p) - arr <= 30]
        if not cand:
            warn["找不到併結對象"].append(f"{t['no']} → {partner} @{sta}")
            continue
        p = max(cand, key=dep)                     # 剛好在併結站變更種別時取後段
        t.setdefault("coupled_with", []).append({"train_id": p["no"], "station_id": sid, "action": "merge"})
        p.setdefault("coupled_with", []).append({"train_id": t["no"], "station_id": sid, "action": "merge"})

    ip = PassInterpolator(topo)
    for t in trains:
        ip.process_train(t)
    trains.sort(key=lambda t: t["segments"][0]["t"][0])
    print(f"\n■ {label}：{len(raw)} 欄 → {len(trains)} 筆（略過純地下鐵 {skipped} 班；併結 {len(merges)}）")
    print(f"   工具另補通過站 {ip.stats['pass_added']}（應為 0＝PDF 已列出完整路徑）")
    print("   種別：", dict(Counter(t["type"] for t in trains)))
    print(f"   對帳：終着時刻 {n_term} 欄、始発時刻 {sum(bool(re.search(r'\d{3,4}$', c['origin'])) for c in raw)} 欄")
    for k, v in warn.items():
        if not v:
            continue
        print(f"   ⚠️  {k} {len(v)}：", *Counter(v).most_common(8), sep="\n        ")
    for k, v in (("無路可通", ip.unreachable), ("速度過高", ip.implausible)):
        if v:
            print(f"   ⚠️  {k}：", v.most_common(8))
    return trains


def main():
    raw = json.load(open(RAW_DIR / "raw_timetable.json", encoding="utf-8"))
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    out = JSON_DIR / "timetable"
    out.mkdir(exist_ok=True)
    for day in ("weekday", "holiday"):
        trains = convert_day(raw[day], topo, day)
        if not trains:
            sys.exit("❌ 0 班，不寫檔")
        with open(out / f"timetable_{day}.json", "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":"))
                                       for t in trains) + "\n]\n")


if __name__ == "__main__":
    main()
