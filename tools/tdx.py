# -*- coding: utf-8 -*-
"""
tdx.py — TDX（運輸資料流通服務）捷運資料：下載與「站別時刻表 → 一班一班的車」

TDX 的捷運時刻表是站別的：某站、往某終點、幾點幾分有車，沒有車次。這裡依「同方向、同終點、同停站模式」
把相鄰停靠站的時刻一一對上，串成列車：
  - 下一站的時刻要落在「站間行駛時間」前 EARLY 分～後 LATE 分之內，由早到晚依序配對、不交叉
  - 對不上前一站的，就是從這站開出（首班車常從中途站發車）
  - 對不上後一站的，看後面有沒有剛好在行駛時間後開出的（首班車跳過幾站，資料卻標成每站停）；都沒有就在那裡結束並警告
  - 到站時刻用資料裡的；沒有的話是前站發車＋行駛時間，但不晚於本站發車
需要環境變數 TDX_CLIENT_ID、TDX_CLIENT_SECRET（TDX 會員中心的 API 金鑰）。
"""
import json
import os
import sys
import time
from collections import Counter, defaultdict
from math import cos, hypot, radians

import requests

TOKEN_URL = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
API = "https://tdx.transportdata.tw/api/basic/v2/Rail/Metro"
EARLY, LATE = 2, 9
DAY_START = 240          # 4:00 以前算前一天的深夜


def download(operator, raw_dir, datasets=("StationOfLine", "Station", "StationTimeTable", "S2STravelTime"), prefix="raw_"):
    """抓一家捷運的資料存進 raw_dir/<prefix><資料集>.json；全部成功才寫檔"""
    cid, secret = os.environ.get("TDX_CLIENT_ID"), os.environ.get("TDX_CLIENT_SECRET")
    if not (cid and secret):
        sys.exit("❌ 需要環境變數 TDX_CLIENT_ID、TDX_CLIENT_SECRET（TDX 會員中心的 API 金鑰）")
    r = requests.post(TOKEN_URL, timeout=30, data={
        "grant_type": "client_credentials", "client_id": cid, "client_secret": secret})
    r.raise_for_status()
    head = {"Authorization": f"Bearer {r.json()['access_token']}"}
    got = {}
    for name in datasets:
        for _ in range(4):
            r = requests.get(f"{API}/{name}/{operator}?%24format=JSON", headers=head, timeout=60)
            if r.status_code != 429:
                break
            time.sleep(20)           # 每分鐘的次數上限
        r.raise_for_status()
        got[name] = r.json()
        if not got[name]:
            sys.exit(f"❌ {operator} {name} 沒有資料，不寫檔")
        time.sleep(2)
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, data in got.items():
        (raw_dir / f"{prefix}{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"📥 {operator} {name}：{len(data)} 筆")


def minutes(hhmm):
    h, m = map(int, hhmm.split(":")[:2])
    t = h * 60 + m
    return t + 1440 if t < DAY_START else t


def match(deps, nexts, run, early=EARLY, late=LATE):
    """前站發車 deps、後站發車 nexts（皆已排序）→ [(i, j)]。不交叉，配對最多者優先，其次與常見的行駛時間最接近"""
    n, m = len(deps), len(nexts)
    best = [[(0, 0)] * (m + 1) for _ in range(n + 1)]
    ok = lambda i, j: run - early <= nexts[j] - deps[i] <= run + late
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1])
            if ok(i, j):
                c, p = best[i + 1][j + 1]
                best[i][j] = max(best[i][j], (c + 1, p - abs(nexts[j] - deps[i] - run)))
    pairs, i, j = [], 0, 0
    while i < n and j < m:
        if ok(i, j):
            c, p = best[i + 1][j + 1]
            if best[i][j] == (c + 1, p - abs(nexts[j] - deps[i] - run)):
                pairs.append((i, j)); i += 1; j += 1
                continue
        if best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return pairs


def chain(stops, deps, dest, run, label="", dwell=lambda st: 0, early=EARLY, late=LATE):
    """dwell(st)：停車分鐘；班距只有兩三分鐘的線要給 dwell 並縮小 early、late，才不會配到前後一班
    stops：依行駛方向的停靠站；deps：站 → {發車: 到站或 None}；run(a, b)：行駛分鐘 → [[(站, 到, 發), …], …]"""
    def arrive(c, st, t, gap):
        a = deps[st][t]
        return a if a is not None and c[-1][2] < a <= t else min(t, c[-1][2] + gap)

    done, broken, open_ = [], [], []                  # open_：還沒到終點的車，依最後一站的發車時刻排序
    prev = None
    for st in stops:
        times = sorted(deps[st])
        if prev is None:
            open_ = [[(st, t, t)] for t in times]
        else:
            gap = run(prev, st)
            pairs = match([c[-1][2] for c in open_], times, gap + dwell(st), early, late)
            left, right = {i for i, _ in pairs}, {j for _, j in pairs}
            nxt = []
            for i, j in pairs:
                c, t = open_[i], times[j]
                nxt.append(c + [(st, arrive(c, st, t, gap), t)])
            for i, c in enumerate(open_):
                if i not in left:
                    broken.append(c)
            nxt += [[(st, t, t)] for j, t in enumerate(times) if j not in right]
            open_ = sorted(nxt, key=lambda c: c[-1][2])
        prev = st
    for c in open_:
        t = c[-1][2] + run(prev, dest)
        done.append(c + [(dest, t, t)])
    pos = {st: i for i, st in enumerate(stops)}
    for c in sorted(broken, key=lambda c: -pos[c[-1][0]]):          # 從後面的站往前接，才能連續接好幾截
        st, _, t = c[-1]
        rest = [d for d in done if pos[d[0][0]] > pos[st] and abs(d[0][2] - t - run(st, d[0][0])) <= EARLY]
        clock = f"{label}：{st} {t // 60:02d}:{t % 60:02d}"
        if rest:
            d = min(rest, key=lambda d: pos[d[0][0]])
            done.remove(d)
            to, _, dep = d[0]
            print(f"   ↪ {clock} 之後直達 {to}")
            done.append(c + [(to, arrive(c, to, dep, run(st, to)), dep)] + d[1:])
        else:
            print(f"   ⚠️ {clock} 發車後接不到下一站")
            done.append(c)
    return [c for c in done if len(c) > 1]


# ---------- 一家捷運 → topology.json、timetable_weekday/holiday.json ----------
# 日別 → (班表檔, 加在車次上的欄位)。day_kind、service_days 見 core.js 的 dayFilter
DAYS = {"平日": ("weekday", {}), "假日": ("holiday", {}), "週六": ("holiday", {"day_kind": "saturday"}), "週日": ("holiday", {"day_kind": "holiday"})}
DWELL = 25 / 60          # 沒有停車時間的站


def build_topology(lines_raw, stations_raw, specs):
    """specs：[(路段 id, 名稱, [深色, 淺色], 站碼)]。站碼寫 [起, 迄]（照 TDX 的站序）；支線在前面加分岔站 [分岔, 起, 迄]，
    只有一站的支線寫 [分岔, 站]；站序不連號的直接列出全部的站（四個以上）。
    → 路段清單、站碼 → 站 id、路段 → 站碼。同名的轉乘站（台北車站 R10／BL12）合併成同一個 id，用先出現的站碼"""
    pos = {s["StationID"]: (s["StationPosition"]["PositionLon"], s["StationPosition"]["PositionLat"]) for s in stations_raw}
    lines = {x["LineID"]: {s["StationID"]: (s["StationName"]["Zh_tw"], s["CumulativeDistance"]) for s in x["Stations"]} for x in lines_raw}
    straight = lambda a, b: hypot((pos[a][0] - pos[b][0]) * cos(radians(25)) * 111.32, (pos[a][1] - pos[b][1]) * 110.57)
    ids, by_name, segments, codes_of = {}, {}, [], {}
    for sid, name, color, ends in specs:
        line = lines["".join(c for c in ends[0][:2] if c.isalpha())]
        order = list(line)
        if len(ends) > 3 or (len(ends) == 2 and ends[1][-1].isalpha()):
            codes = ends
        else:
            codes = ends[:-2] + order[order.index(ends[-2]):order.index(ends[-1]) + 1]
        stations, km = [], 0
        for i, c in enumerate(codes):
            if i:
                a = codes[i - 1]
                gap = line[c][1] - line[a][1]
                if gap < 0:                        # 支線的里程從分岔站重新起算
                    gap = line[c][1]
                if gap < straight(a, c) / 2:       # 累計里程是錯的，或沒有
                    print(f"   里程改用直線距離：{line[a][0]}–{line[c][0]} {gap:.2f} → {straight(a, c) * 1.05:.2f} km")
                    gap = straight(a, c) * 1.05
                km += gap
            ids[c] = by_name.setdefault(line[c][0], c)
            stations.append({"id": ids[c], "name": line[c][0], "km": round(km, 2)})
        codes_of[sid] = codes
        segments.append({"id": sid, "name": name, "map_color": color, "stations": stations})
    return segments, ids, codes_of


def travel_times(s2s, extra=None):
    """S2STravelTime（相鄰站、常只有單方向，反方向視為相同）→ {(站, 站): 行駛分鐘}、停車分鐘的函式"""
    runs, dwells = {}, {}
    for (a, b), m in (extra or {}).items():
        runs[a, b] = runs[b, a] = m
    for x in s2s:
        for t in x["TravelTimes"]:
            a, b = t["FromStationID"], t["ToStationID"]
            runs[a, b] = runs[b, a] = t["RunTime"] / 60
            if t["StopTime"]:
                dwells[a] = t["StopTime"] / 60
    return runs, lambda st: dwells.get(st, DWELL)


def measured_runs(timetable, routes, codes_of, average):
    """沒有站間行駛時間（或只精確到分）的：同一路線相鄰兩站的班次一一對上，
    取「後站到站 − 前站發車」的平均（average：median、mean），分鐘"""
    times = defaultdict(dict)
    for x in timetable:
        times[x["RouteID"], x["ServiceDay"]["ServiceTag"], x["DestinationStaionID"]][x["StationID"]] = \
            sorted((minutes(t["DepartureTime"]), minutes(t["ArrivalTime"])) for t in x["Timetables"])
    gaps = defaultdict(list)
    for (route, _, dest), at in times.items():
        for seg in routes[route][1]:
            codes = codes_of[seg]
            for a, b in list(zip(codes, codes[1:])) + list(zip(codes[1:], codes)):
                if a in at and b in at and len(at[a]) == len(at[b]) and at[b][0][0] > at[a][0][0]:
                    gaps[frozenset((a, b))] += [q[1] - p[0] for p, q in zip(at[a], at[b])]
    return {tuple(k): max(average(v), 0.5) for k, v in gaps.items()}


def consistent(stops, deps, run, dwell):
    """TDX 有些站的時刻整欄是錯的（環狀線的中和照抄景安，兩站差 3 分多）。
    兩站的班次有九成以上能用行駛時間對上才算相符，取彼此一路相符、站數最多的一串"""
    def fits(a, b):
        x, y = sorted(deps[a]), sorted(deps[b])
        return len(match(x, y, run(a, b) + dwell(b), 2, 3)) >= 0.9 * min(len(x), len(y))
    best = [(1, None)] * len(stops)
    for j in range(len(stops)):
        for i in range(j - 1, -1, -1):
            if best[i][0] + 1 > best[j][0] and fits(stops[i], stops[j]):
                best[j] = (best[i][0] + 1, i)
    j, keep = max(range(len(stops)), key=lambda j: best[j][0]), []
    while j is not None:
        keep.insert(0, stops[j])
        j = best[j][1]
    return keep


def fill(train, codes, first, run, dwell):
    """補上被剔除的站：中間的依行駛時間比例內插，起站被剔除的（first）往回推"""
    if first and train[0][0] == first[-1]:
        head = [(first[-1], train[0][2] - dwell(first[-1]), train[0][2])]
        for a, b in zip(first[-2::-1], first[:0:-1]):
            t = head[0][1] - run(a, b)
            head.insert(0, (a, t - (dwell(a) if a != first[0] else 0), t))
        train = head + train[1:]
    out = [train[0]]
    for (a, _, dep), nxt in zip(train, train[1:]):
        inner = codes[codes.index(a) + 1:codes.index(nxt[0])]
        whole = run(a, nxt[0])
        for c in inner:
            t = dep + (nxt[1] - dep) * run(a, c) / whole
            out.append((c, t, t + dwell(c) * min(1, (nxt[1] - dep) / whole)))
        out.append(nxt)
    return out


def make_trains(timetable, routes, codes_of, ids, runs, dwell, days=DAYS):
    """StationTimeTable → {weekday／holiday: [(發車, 車種, 路線代號, 日別欄位, segments), …]}。
    routes：營運路線（沒有就用路線代號）→ (車種, 依序經過的路段)"""
    groups, total, skipped = defaultdict(lambda: defaultdict(dict)), Counter(), Counter()
    for x in timetable:
        tag, route = x["ServiceDay"]["ServiceTag"], x.get("RouteID") or x["LineID"]
        if route not in routes:
            sys.exit(f"❌ 沒見過的營運路線 {route}，請加進 ROUTES")
        if x["StationID"] == x["DestinationStaionID"]:       # 終點站的「發車」是折返或進廠
            skipped[tag] += len(x["Timetables"])
            continue
        deps = groups[tag, route, x["DestinationStaionID"]][x["StationID"]]
        for t in x["Timetables"]:
            dep, arr = minutes(t["DepartureTime"]), t.get("ArrivalTime")
            total[tag] += dep not in deps
            deps[dep] = minutes(arr) if arr else None

    trains, used = defaultdict(list), Counter()
    for (tag, route, dest), deps in sorted(groups.items()):
        kind, segs = routes[route]
        codes = codes_of[segs[0]]
        if len(segs) > 1:
            codes = codes[:codes.index(codes_of[segs[1]][0])] + codes_of[segs[1]]
        forward = codes.index(dest) > max(codes.index(s) for s in deps)
        if not forward:
            codes = codes[::-1]
        stops = [s for s in codes if s in deps]
        i = codes.index(stops[0])
        if stops + [dest] != codes[i:i + len(stops) + 1]:
            print(f"   ⚠️ {tag} {route} 往{dest}：中間有站沒有時刻 {stops}")

        def run(a, b):
            i, j = codes.index(a), codes.index(b)
            return sum(runs[codes[n], codes[n + 1]] for n in range(i, j)) + sum(dwell(c) for c in codes[i + 1:j])
        keep = consistent(stops, deps, run, dwell)
        got = chain(keep, deps, dest, run, f"{tag} {kind} 往{dest}", dwell, 2, 3)
        used[tag] += sum(len(c) - (c[-1][0] == dest) for c in got)
        if keep != stops:
            bad = [s for s in stops if s not in keep]
            total[tag] -= sum(len(deps[s]) for s in bad)
            print(f"   🩹 {tag} {kind} 往{dest}：{'、'.join(bad)} 的時刻與前後站矛盾，改用內插")
            got = [fill(c, codes, codes[i:codes.index(keep[0]) + 1] if keep[0] != stops[0] else [], run, dwell) for c in got]
        print(f"{tag} {route} 往 {dest}：{len(got)} 班，起站 {dict(Counter(c[0][0] for c in got))}")
        day, extra = days[tag]
        for c in got:
            parts = []                           # 跨路段的車在分岔站切開
            for s in segs if forward else segs[::-1]:
                p = [(ids[st], a, d) for st, a, d in c if st in codes_of[s]]
                if len(p) > 1:
                    parts.append(segment(s, p))
            trains[day].append((c[0][2], kind, route.split("-")[0], extra, parts))
    for tag in total:
        print(f"{'✅' if total[tag] == used[tag] else '❌'} {tag}：原始 {total[tag]} 筆發車，串進列車 {used[tag]} 筆（另略過終點站 {skipped[tag]} 筆）")
    return trains


def estimate(codes, runs, dwell, line, frequency, first_last, headway=None, boosts=()):
    """沒有時刻表的路線：依首末班車（FirstLastTimetable）與班距（Frequency）排出預估的車 → {日別: [[(站, 到, 發), …], …]}
    headway：{尖峰旗標: 分}，班距只有範圍時取的值；boosts：[(日別, 終點, 起, 迄, 分)]，某方向某段時間另外加密的班距，
    時段都看起站的發車時刻"""
    ends = [x for x in first_last if x["LineID"] == line]

    def ride(order, i, t):                       # 從第 i 站 t 分開出，一路開到底
        c = [(order[i], t, t)]
        for a, b in zip(order[i:], order[i + 1:]):
            arr = c[-1][2] + runs[a, b]
            c.append((b, arr, arr + (dwell(b) if b != order[-1] else 0)))
        return c

    out = defaultdict(list)
    for f in frequency:
        if f["LineID"] != line:
            continue
        day = DAYS[f["ServiceDay"]["ServiceTag"]][0]
        slots = [(minutes(h["StartTime"]), minutes(h["EndTime"]),
                  h["MinHeadwayMins"] if h["MinHeadwayMins"] == h["MaxHeadwayMins"] else headway[h["PeakFlag"]]) for h in f["Headways"]]
        for order in (codes, codes[::-1]):
            slots_here = [(minutes(a), minutes(b), h) for d, dest, a, b, h in boosts if (d, dest) == (day, order[-1])] + slots
            at = {x["StationID"]: x for x in ends if x["DestinationStaionID"] == order[-1]
                  and x["ServiceDay"]["Monday" if day == "weekday" else "Sunday"]}
            first, last = ([minutes(at[c][k]) for c in order[:-1]] for k in ("FirstTrainTime", "LastTrainTime"))
            # 首班：各站時刻比前一站早的，就是從那站開出的另一班
            out[day] += [ride(order, i, t) for i, t in enumerate(first) if i and t < first[i - 1]]
            t = first[0]
            while t < last[0]:
                out[day].append(ride(order, 0, t))
                t += next((h for a, b, h in slots_here if a <= t < b), max(slots, key=lambda x: x[1])[2])   # 過了最後一個時段就沿用它
            # 末班：各站都用公布的時刻（會在大安等其他線的末班車）
            c = [(order[0], last[0], last[0])]
            for a, b, t in zip(order, order[1:], last[1:]):
                c.append((b, min(t, c[-1][2] + runs[a, b]), t))
            end = last[-1] + runs[order[-2], order[-1]]
            out[day].append(c + [(order[-1], end, end)])
    return out


def segment(sid, stops):
    """[(站 id, 到, 發), …] → 時刻表的一個 segment"""
    return {"id": sid, "s": [st for st, _, _ in stops], "t": [round(t, 2) for _, a, d in stops for t in (a, d)],
            "v": [0] + [1] * (len(stops) - 2) + [3]}


def write(json_dir, operator, segments, trains):
    (json_dir / "topology.json").write_text(json.dumps({"operator_id": operator, "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    seq = Counter()
    for day, list_ in trains.items():
        out = []
        for _, kind, line, extra, parts in sorted(list_, key=lambda x: x[0]):
            seq[day, line] += 1                  # 沒有公開車次：自編號，只當主鍵（show_train_id: false）
            out.append({"no": f"{line}{seq[day, line]:04d}", "type": kind, **extra, "segments": parts})
        path = json_dir / "timetable" / f"timetable_{day}.json"
        path.parent.mkdir(exist_ok=True)
        path.write_text("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in out) + "\n]\n", encoding="utf-8")
        print(f"✅ {path.name}：{len(out)} 班")
