"""raw/ 的 GTFS → 車站、每班車的停站、實體路網圖（build_topology 與 convert_timetable 共用）。

GTFS 只列停靠站，但有每班車的累計里程。把所有「相鄰停靠」由短到長放進圖裡：兩站之間若已有
差不多長的路，就表示中間有通過站；沒有的才是真正相鄰的兩站。
"""
import csv
import heapq
import math
from collections import defaultdict
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "raw"

# 路網圖推不出來的邊（公尺；None＝用直線距離估）
EXTRA_EDGES = [
    ("Bodegraven", "Alphen a/d Rijn", None),       # 鐵路存在，但目前的班表沒有列車直通
]
# HSL 本線不經過 Breda 站：Rotterdam–Noorderkempen 要有自己的邊，否則 Eurostar 會畫成通過 Breda
HSL = ("Rotterdam Centraal", "Noorderkempen", "Antwerpen-Centraal")
# 保存鐵路（Miljoenenlijn）的站沒有車站代碼，也與一般路網不相通 → 不收
SKIP_AGENCIES = {"Miljoenenlijn"}


def rows(name):
    with open(RAW / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def minutes(t):
    h, m, s = t.split(":")
    return int(h) * 60 + int(m) + (1 if int(s) >= 30 else 0)


class Feed:
    def __init__(self):
        agencies = {a["agency_id"]: a["agency_name"] for a in rows("agency.txt")}
        self.routes = {r["route_id"]: {**r, "agency": agencies[r["agency_id"]]} for r in rows("routes.txt")}
        self.trips = {t["trip_id"]: t for t in rows("trips.txt")
                      if self.routes[t["route_id"]]["agency"] not in SKIP_AGENCIES}
        stops = {s["stop_id"]: s for s in rows("stops.txt")}
        area = {i: s["parent_station"] or i for i, s in stops.items()}
        # 站 id 用荷鐵的車站代碼（ut、asd…），比 GTFS 的流水號穩定
        code = {area[i]: s["zone_id"][4:].upper() for i, s in stops.items() if s["zone_id"].startswith("IFF:")}
        self.name, self.pos = {}, {}
        # 座標取各月台的平均：境外站的「車站」常是 (0, 0)，月台才有值（也有反過來的）
        points = defaultdict(list)
        for i, s in stops.items():
            if i != area[i] and float(s["stop_lat"]) > 1:
                points[area[i]].append((float(s["stop_lon"]), float(s["stop_lat"])))
        for a, c in code.items():
            self.name[c] = stops[a]["stop_name"]
            pts = points[a] or [(float(stops[a]["stop_lon"]), float(stops[a]["stop_lat"]))]
            if pts[0][1] > 1:
                self.pos[c] = tuple(sum(v) / len(pts) for v in zip(*pts))
        self.by_name = {n: c for c, n in self.name.items()}
        if len(self.by_name) != len(self.name):
            raise SystemExit("❌ 有同名車站，路線定義不能只用站名")

        self.calls = defaultdict(list)       # trip_id → [(序, 站, 里程 m, 到, 發)]
        for s in rows("stop_times.txt"):
            if s["trip_id"] in self.trips:
                self.calls[s["trip_id"]].append((
                    int(s["stop_sequence"]), code[area[s["stop_id"]]], float(s["shape_dist_traveled"]),
                    minutes(s["arrival_time"]), minutes(s["departure_time"])))
        for c in self.calls.values():
            c.sort()
            for i in range(len(c) - 1, 0, -1):          # 同一站連續記兩筆（換月台）→ 併成一次停靠
                if c[i][1] == c[i - 1][1]:
                    c[i - 1:i + 1] = [(*c[i - 1][:4], c[i][4])]
        self._fill_positions()
        self.dates = defaultdict(set)        # service_id → {YYYYMMDD}
        for c in rows("calendar_dates.txt"):
            if c["exception_type"] == "1":
                self.dates[c["service_id"]].add(c["date"])
        self._build_graph()

    def _fill_positions(self):
        """完全沒有座標的境外站：取前後停靠站的中點（只用來估里程）。"""
        near = defaultdict(set)
        for calls in self.calls.values():
            for p, q in zip(calls, calls[1:]):
                near[p[1]].add(q[1])
                near[q[1]].add(p[1])
        self.guessed = [c for c in self.name if c not in self.pos]
        while todo := [c for c in self.name if c not in self.pos]:
            found = {c: [self.pos[n] for n in near[c] if n in self.pos] for c in todo}
            found = {c: tuple(sum(v) / len(p) for v in zip(*p)) for c, p in found.items() if p}
            if not found:
                raise SystemExit(f"❌ 沒有座標：{[self.name[c] for c in todo]}")
            self.pos.update(found)

    def crow(self, a, b):
        (x1, y1), (x2, y2) = self.pos[a], self.pos[b]
        return math.hypot((x1 - x2) * 111320 * math.cos(math.radians((y1 + y2) / 2)), (y1 - y2) * 111200)

    def leg(self, a, b, metres):
        """兩停靠之間的里程；境外常只有 0 或 1 公尺，比直線還短的不可信，回 None。"""
        return metres if metres >= self.crow(a, b) * 0.93 - 150 else None

    def _build_graph(self):
        pairs = {}
        for c in self.calls.values():
            for p, q in zip(c, c[1:]):
                key = tuple(sorted((p[1], q[1])))
                m = self.leg(p[1], q[1], q[2] - p[2])
                d = (0, m) if m and m > 100 else (1, max(500, self.crow(p[1], q[1]) * 1.05))
                pairs[key] = min(pairs.get(key, (9, 0)), d)
        for a, b, m in EXTRA_EDGES:
            a, b = self.by_name[a], self.by_name[b]
            pairs[tuple(sorted((a, b)))] = (0, m or self.crow(a, b) * 1.03)
        rtd, nk, antw = (self.by_name[n] for n in HSL)
        through = pairs[tuple(sorted((rtd, antw)))][1]
        pairs[tuple(sorted((rtd, nk)))] = (0, through - pairs[tuple(sorted((nk, antw)))][1])

        self.adj = defaultdict(dict)
        for (a, b), (guess, d) in sorted(pairs.items(), key=lambda x: (x[1][1], x[0])):
            hsl = {a, b} == {rtd, nk}
            slack = 1.3 if guess else 1.03       # 里程是估的，放寬一點
            if hsl or not self.shortest(a, b, d * slack + 300):
                self.adj[a][b] = self.adj[b][a] = d

    def shortest(self, a, b, limit=math.inf):
        best, heap = {}, [(0.0, a, (a,))]
        while heap:
            d, n, path = heapq.heappop(heap)
            if n == b:
                return d, path
            if n in best:
                continue
            best[n] = d
            for m, w in self.adj[n].items():
                if m not in best and d + w <= limit:
                    heapq.heappush(heap, (d + w, m, path + (m,)))
        return None

    def route(self, a, b, metres):
        """a→b 實際走的路：所有走法裡，里程與班表最接近的；班表里程不可信時取最短。"""
        key = (a, b, round(metres, -2))
        cache = self.__dict__.setdefault("_routes", {})
        if key in cache:
            return cache[key]
        short = self.shortest(a, b)
        real = self.leg(a, b, metres)
        best = short
        if short and real and real > short[0] * 1.03 + 300:
            limit = real * 1.03 + 500
            to_b = self._distances(b, limit)
            stack, tried = [(0.0, a, (a,))], 0
            while stack and tried < 200000:
                d, n, path = stack.pop()
                tried += 1
                if n == b:
                    if abs(d - real) < abs(best[0] - real):
                        best = (d, path)
                    continue
                for m, w in self.adj[n].items():
                    if m not in path and d + w + to_b.get(m, math.inf) <= limit:
                        stack.append((d + w, m, path + (m,)))
        cache[key] = best and (*self._prefer_hsl(*best), real)
        return cache[key]

    def _prefer_hsl(self, d, path):
        """Rotterdam–Antwerpen 的新舊兩線里程幾乎一樣（94.6 與 94.2 km），靠里程分不出來。
        這裡的 path 中間都不停車，而不停車的都是走 HSL（舊線的車會停 Dordrecht、Roosendaal）。"""
        ends = [self.by_name[HSL[0]], self.by_name[HSL[2]]]
        if all(x in path for x in ends):
            i, j = sorted(path.index(x) for x in ends)
            path = path[:i + 1] + (self.by_name[HSL[1]],) + path[j:]
            d = sum(self.adj[a][b] for a, b in zip(path, path[1:]))
        return d, path

    def _distances(self, src, limit):
        out, heap = {}, [(0.0, src)]
        while heap:
            d, n = heapq.heappop(heap)
            if n in out:
                continue
            out[n] = d
            for m, w in self.adj[n].items():
                if m not in out and d + w <= limit:
                    heapq.heappush(heap, (d + w, m))
        return out
