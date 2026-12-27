"""raw/ 的班表 → json/timetable/timetable_all.json、service_calendar.json、available_dates.json

    py data/Italy/Rail/script/convert_timetable.py

與荷蘭相同：全年的車放在一份檔案，每班車的 service 指向 service_calendar.json 裡的行駛日
（位元表，第一個位元是 start 那天）。兩停靠之間走哪條路由 feed.py 的軌跡決定，通過站依里程內插。
"""
import datetime
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from feed import load

sys.stdout.reconfigure(encoding="utf-8")
JSON_DIR = Path(__file__).resolve().parent.parent / "json"

TYPES = {
    "Trenitalia": {"FR": "Frecciarossa", "FA": "Frecciargento", "FB": "Frecciabianca", "IC": "Intercity",
                   "ICN": "Intercity Notte", "EC": "EuroCity", "EN": "EuroNight", "EXP": "Espresso",
                   "RV": "Regionale Veloce", "REG": "Regionale", "SFM": "SFM", "MET": "Metropolitano"},
    "Trenitalia Tper": {"REG": "Regionale"},
    "Trenord": {"RE": "RegioExpress", "R": "Regionale", "S": "Suburbano", "TN": "Regionale"},
    "Italo": {"Italo": "Italo"},
}
FAST = {"Frecciarossa", "Frecciargento", "Italo"}


class Run:
    """一筆要輸出的車；couple＝(主車次的 Run, 分割或併結的站, 動作)"""
    def __init__(self, trip, first, last, days, couple=None):
        self.trip, self.first, self.last, self.days, self.couple = trip, first, last, days, couple
        self.kind = TYPES[trip.agency][trip.kind]


def hops(trip):
    return [(a[0], a[2], b[0], b[1]) for a, b in zip(trip.calls, trip.calls[1:])]


def split_runs(trips):
    """分割、併結的列車在來源裡各記全程（夜車到 Palermo 與 Siracusa、TILO 的 S10 與 S50）→ 共同的區間只留一筆，
    另一筆從分割站開始（或到併結站為止），以 coupled_with 相連；完全包含在別筆裡的不收。"""
    index = defaultdict(list)
    for i, t in enumerate(trips):
        for h in hops(t):
            index[h].append(i)
    order = sorted(range(len(trips)), key=lambda i: (-len(trips[i].calls), trips[i].no, i))
    rank = {i: k for k, i in enumerate(order)}
    runs, main, stats = [], {}, Counter()
    for i in order:
        t = trips[i]
        mine = hops(t)
        shared = Counter(j for h in mine for j in index[h] if rank[j] < rank[i])
        rest = set(t.dates)
        for j, n in shared.most_common():
            o = trips[j]
            days = rest & o.dates
            if not days or n < (1 if o.no == t.no and o.agency == t.agency else 2 if o.agency == t.agency else 4):
                continue
            same = [h in set(hops(o)) for h in mine]
            if all(same):
                stats["包含在別筆"] += 1
            elif same[0] and same.index(False) == n:            # 前段共同：在中途分割
                runs.append(Run(t, n, len(t.calls) - 1, days, (j, t.calls[n][0], "split")))
                stats["分割"] += 1
            elif same[-1] and same[::-1].index(False) == n:     # 後段共同：在中途併結
                k = len(mine) - n
                runs.append(Run(t, 0, k, days, (j, t.calls[k][0], "merge")))
                stats["併結"] += 1
            else:
                continue
            rest -= days
        if rest:
            main[i] = Run(t, 0, len(t.calls) - 1, frozenset(rest))
            runs.append(main[i])
    for r in runs:
        if r.couple:
            host = main.get(r.couple[0])
            r.couple = (host, *r.couple[1:]) if host and host.days & r.days else None
    return runs, stats


def convert(feed, run, edge_seg, inside, problems):
    """一班車 → segments；完全在拓樸外的回 None。"""
    calls = run.trip.calls[run.first:run.last + 1]
    paths = run.trip.paths[run.first:run.last]
    # 1. 展開成逐站的點：[站, 到, 發, 是否停靠]，links[i] 是第 i 點到第 i+1 點的路段（None＝拓樸外）
    pts, links = [[*calls[0], True]], []
    for p, q, track in zip(calls, calls[1:], paths):
        if p[0] == q[0]:                                        # 同一站連續記兩筆
            pts[-1][2] = q[2]
            continue
        path = [p[0]]
        for a, b in zip(track or (p[0], q[0]), (track or (p[0], q[0]))[1:]):
            step = (a, b) if b in feed.adj[a] else feed.route(a, b, run.kind in FAST)
            if not step:
                problems["無路"][feed.name[a], feed.name[b]] += 1
                step = (a, b)
            path += step[1:]
        if len(set(path)) < len(path):                          # 補路時折返：整段重找
            path = list(feed.route(p[0], q[0], run.kind in FAST) or path)
        size = [feed.adj[a].get(b, 1000) for a, b in zip(path, path[1:])]
        total, done = sum(size), 0.0
        speed = total / 1000 / (max(q[1] - p[2], 0.5) / 60)
        if speed > (320 if run.kind in FAST else 210) and total > 8000:
            problems["過快"][feed.name[p[0]], feed.name[q[0]], round(speed)] += 1
        for a, b, d in zip(path, path[1:], size):
            done += d
            links.append(edge_seg.get(frozenset((a, b))))
            t = round(p[2] + (q[1] - p[2]) * done / total, 1)
            pts.append([b, t, t, False])
        pts[-1] = [*q, True]
    if not any(links):
        return None

    # 2. 依路段切開。拓樸外的部分只列停靠站，頭尾保留拓樸內的交界站
    pieces = []
    for i, seg in enumerate(links):
        if not pieces or pieces[-1][0] != seg:
            pieces.append((seg, [i]))
        pieces[-1][1].append(i + 1)
    out = []
    for seg, idx in pieces:
        if seg is None:
            idx = [i for k, i in enumerate(idx) if pts[i][3] or k in (0, len(idx) - 1)]
            stations = [pts[i][0] if pts[i][0] in inside else feed.name[pts[i][0]] for i in idx]
        else:
            stations = [pts[i][0] for i in idx]
        v = [2 if not pts[i][3] else 0 if k == 0 else 3 if k == len(idx) - 1 else 1 for k, i in enumerate(idx)]
        piece = {"id": seg or "other", "s": stations, "t": [x for i in idx for x in (pts[i][1], pts[i][2])], "v": v}
        if seg is None:
            piece.update(is_other=True, system_name="境外")
        out.append(piece)
    return out


def main():
    feed = load()
    topology = json.loads((JSON_DIR / "topology.json").read_text(encoding="utf-8"))
    edge_seg = {frozenset((a["id"], b["id"])): seg["id"] for seg in topology["segments"]
                for a, b in zip(seg["stations"], seg["stations"][1:])}
    inside = {s["id"] for seg in topology["segments"] for s in seg["stations"]}
    problems = defaultdict(Counter)

    # 同車次、同時刻、同停站的合成一筆，行駛日取聯集
    merged = {}
    for t in feed.trips:
        k = (t.agency, t.no, t.kind, tuple(t.calls))
        if k in merged:
            merged[k].dates |= t.dates
            merged[k].paths = [a or b for a, b in zip(merged[k].paths, t.paths)]
        else:
            merged[k] = t
    runs, stats = split_runs(list(merged.values()))

    all_dates = sorted({d for r in runs for d in r.days})
    day0 = datetime.datetime.strptime(all_dates[0], "%Y%m%d").date()
    offset = {d: (datetime.datetime.strptime(d, "%Y%m%d").date() - day0).days for d in all_dates}

    trains, dropped = [], Counter()
    for r in runs:
        segments = convert(feed, r, edge_seg, inside, problems)
        if not segments:
            dropped[r.trip.agency, r.kind] += 1
            continue
        t = {"no": r.trip.no, "type": r.kind, "operator": r.trip.agency, "segments": segments}
        if r.trip.line:
            t["line"] = r.trip.line
        r.out = t
        trains.append(r)
    # 主車次排前面，才會拿到不加編號的車次
    trains.sort(key=lambda r: (r.trip.no.zfill(6), r.couple is not None, r.trip.agency != "Trenitalia",
                               r.out["segments"][0]["t"][1]))

    # 車次是前端的主鍵：同一天有兩班同號的（Trenitalia 與 Trenord 會撞號），後面的加「|2」（顯示時只取 | 之前）
    by_no = defaultdict(list)
    for r in trains:
        base, n = r.out["no"], 1
        while any(r.days & other for other in by_no[r.out["no"]]):
            n += 1
            r.out["no"] = f"{base}|{n}"
        by_no[r.out["no"]].append(r.days)
    for r in trains:
        if r.couple and hasattr(r.couple[0], "out"):
            host, station, action = r.couple
            if station in inside:
                r.out["coupled_with"] = [{"train_id": host.out["no"], "station_id": station, "action": action}]

    patterns = {}
    for r in trains:
        r.out["service"] = patterns.setdefault(sum(1 << offset[d] for d in r.days), len(patterns))
    span = max(offset.values()) + 1

    def hexed(bits):        # 每 4 天一個十六進位字，最早的一天是最低位元
        return "".join(f"{bits >> i & 15:x}" for i in range(0, span, 4))

    def dump(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"✅ {path.name}：{path.stat().st_size / 1e6:.1f} MB")

    dump(JSON_DIR / "timetable" / "timetable_all.json", [r.out for r in trains])
    dump(JSON_DIR / "service_calendar.json", {"start": day0.isoformat(), "patterns": [hexed(b) for b in patterns]})
    dump(JSON_DIR / "available_dates.json", [f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in all_dates])

    print(f"{len(feed.trips)} 筆 → {len(trains)} 筆車次、{len(patterns)} 種行駛日，{all_dates[0]}～{all_dates[-1]}；{dict(stats)}")
    for d in ("20270113", "20270117"):
        print(d, sum(d in r.days for r in trains), Counter(r.trip.agency for r in trains if d in r.days).most_common())
    print("車種：", Counter((r.trip.agency, r.kind) for r in trains).most_common())
    print("同日重複車次：", sum("|" in r.out["no"] for r in trains), "；拓樸外、不收：", dict(dropped))
    for what, c in problems.items():
        print(f"⚠️ {what} {len(c)} 種 {sum(c.values())} 筆：", c.most_common(25))


if __name__ == "__main__":
    main()
