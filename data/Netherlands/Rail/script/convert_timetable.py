"""raw/ 的 GTFS → json/timetable/timetable_all.json、service_calendar.json、available_dates.json

    py data/Netherlands/Rail/script/convert_timetable.py

全年只有約兩萬種車次，但一天就有六千多班，逐日存檔會大量重複 → 全部放在一份檔案，每班車的 service 指向
service_calendar.json 裡的行駛日（位元表，第一個位元是 start 那天）。
兩停靠之間走哪條路，由班表的里程決定（Feed.route）；通過站依里程內插。
"""
import datetime
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from feed import Feed

sys.stdout.reconfigure(encoding="utf-8")
JSON_DIR = Path(__file__).resolve().parent.parent / "json"

# 班表的 trip_long_name 就是車種；只有大小寫不一致的要統一
TYPES = {"Eurocity Direct": "EuroCity Direct"}


def segment_index(topology):
    edge_seg = {}
    for seg in topology["segments"]:
        for a, b in zip(seg["stations"], seg["stations"][1:]):
            edge_seg[frozenset((a["id"], b["id"]))] = seg["id"]
    return edge_seg


def convert(feed, calls, edge_seg, problems):
    """一班車 → segments；完全在拓樸外的回 None。"""
    # 1. 展開成逐站的點：[站, 到, 發, 是否停靠]，links[i] 是第 i 點到第 i+1 點的路段（None＝拓樸外）
    pts, links = [[calls[0][1], calls[0][3], calls[0][4], True]], []
    for p, q in zip(calls, calls[1:]):
        found = feed.route(p[1], q[1], q[2] - p[2])
        if not found:
            problems["無路"][(feed.name[p[1]], feed.name[q[1]])] += 1
            links.append(None)
            pts.append([q[1], q[3], q[4], True])
            continue
        total, path, real = found
        if real and abs(total - real) > max(1500, real * 0.05):
            problems["里程不符"][(feed.name[p[1]], feed.name[q[1]], round(real / 1000), round(total / 1000))] += 1
        done, inner = 0.0, []
        for a, b in zip(path, path[1:]):
            done += feed.adj[a][b]
            seg = edge_seg.get(frozenset((a, b)))
            links.append(seg)
            t = round(p[4] + (q[3] - p[4]) * done / total, 1)
            pts.append([b, t, t, False] if b != q[1] or done < total - 1 else [q[1], q[3], q[4], True])
    if not any(links):
        return None

    # 2. 依路段切開。拓樸外的部分只列停靠站，頭尾保留拓樸內的交界站
    runs = []
    for i, seg in enumerate(links):
        if not runs or runs[-1][0] != seg:
            runs.append((seg, [i]))
        runs[-1][1].append(i + 1)
    out = []
    for seg, idx in runs:
        if seg is None:
            idx = [i for k, i in enumerate(idx) if pts[i][3] or k in (0, len(idx) - 1)]
            # 交界站之外都用站名（前端以「id 在不在拓樸」判斷是不是他社站）
            stations = [pts[i][0] if pts[i][0] in feed.inside else feed.name[pts[i][0]] for i in idx]
        else:
            stations = [pts[i][0] for i in idx]
        v = [2 if not pts[i][3] else 0 if k == 0 else 3 if k == len(idx) - 1 else 1 for k, i in enumerate(idx)]
        piece = {"id": seg or "other", "s": stations, "t": [x for i in idx for x in (pts[i][1], pts[i][2])], "v": v}
        if seg is None:
            piece.update(is_other=True, system_name="境外")
        out.append(piece)
    return out


def main():
    feed = Feed()
    topology = json.loads((JSON_DIR / "topology.json").read_text(encoding="utf-8"))
    edge_seg = segment_index(topology)
    feed.inside = {s["id"] for seg in topology["segments"] for s in seg["stations"]}
    problems = defaultdict(Counter)

    all_dates = sorted({d for t in feed.trips.values() for d in feed.dates[t["service_id"]]})
    day0 = datetime.datetime.strptime(all_dates[0], "%Y%m%d").date()
    offset = {d: (datetime.datetime.strptime(d, "%Y%m%d").date() - day0).days for d in all_dates}

    # 同車次、同時刻、同停站的合成一筆，行駛日取聯集
    merged = {}
    for tid, trip in feed.trips.items():
        calls = feed.calls[tid]
        if len(calls) < 2:
            continue
        route = feed.routes[trip["route_id"]]
        kind = TYPES.get(trip["trip_long_name"], trip["trip_long_name"])
        key = (trip["trip_short_name"], kind, route["agency"], route["route_short_name"],
               tuple((c[1], c[3], c[4]) for c in calls))
        merged.setdefault(key, [calls, set()])[1].update(offset[d] for d in feed.dates[trip["service_id"]])

    trains, dropped = [], Counter()
    for (no, kind, agency, line, _), (calls, days) in merged.items():
        segments = convert(feed, calls, edge_seg, problems)
        if not segments:
            dropped[(agency, kind)] += 1
            continue
        trains.append(({"no": no, "type": kind, "operator": agency, "line": line, "segments": segments}, days))
    trains.sort(key=lambda x: (x[0]["no"].zfill(6), x[0]["segments"][0]["t"][1]))

    # 車次是前端的主鍵：同一天有兩班同號的（分段記錄的國際列車），後面的加「|2」（顯示時只取 | 之前）
    by_no = defaultdict(list)
    for train, days in trains:
        base, n = train["no"], 1
        while any(days & other for other in by_no[train["no"]]):
            n += 1
            train["no"] = f"{base}|{n}"
        by_no[train["no"]].append(days)

    patterns = {}
    for train, days in trains:
        bits = sum(1 << d for d in days)
        train["service"] = patterns.setdefault(bits, len(patterns))
    span = max(offset.values()) + 1

    def hexed(bits):        # 每 4 天一個十六進位字，最早的一天是最低位元
        return "".join(f"{bits >> i & 15:x}" for i in range(0, span, 4))

    def dump(path, data):
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"✅ {path.name}：{path.stat().st_size / 1e6:.1f} MB")

    dump(JSON_DIR / "timetable" / "timetable_all.json", [t for t, _ in trains])
    dump(JSON_DIR / "service_calendar.json", {"start": day0.isoformat(), "patterns": [hexed(b) for b in patterns]})
    dump(JSON_DIR / "available_dates.json", [f"{d[:4]}-{d[4:6]}-{d[6:]}" for d in all_dates])

    print(f"{len(feed.trips)} 筆 → {len(trains)} 種車次、{len(patterns)} 種行駛日，{all_dates[0]}～{all_dates[-1]}")
    print("車種：", Counter(t["type"] for t, _ in trains).most_common())
    print("同日重複車次：", sum("|" in t["no"] for t, _ in trains))
    print("拓樸外、不收：", dict(dropped))
    for what, c in problems.items():
        print(f"⚠️ {what} {len(c)} 種 {sum(c.values())} 筆：", c.most_common(25))


if __name__ == "__main__":
    main()
