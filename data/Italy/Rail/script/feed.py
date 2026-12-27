"""raw/ 的四份班表（Trenitalia GTFS、Trenord GTFS、Italo NeTEx、Trenitalia Tper 的 PDF）→ 車站、每班車的停站、實體路網圖。

build_topology 與 convert_timetable 共用。Trenitalia 有每班車的軌跡（shapes），兩停靠之間經過哪些站
直接從軌跡看，所以高鐵新線與平行的傳統線分得開；其他幾家沒有軌跡，在推出來的路網圖上找路。
"""
import csv
import datetime
import gzip
import heapq
import io
import json
import math
import pickle
import re
import statistics
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import tper

RAW = Path(__file__).resolve().parent.parent / "raw"
NETEX = "{http://www.netex.org.uk/netex}"
WEEK = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

# 三家都有資料的期間（Italo 從 12/25 起；Trenitalia 到 6/12 改點）
FIRST, LAST = "20261225", "20270612"

# Trenord 與 Trenitalia 是同一站、但代碼不同的（Trenord 的代碼去掉開頭字母就是 Trenitalia 的；瑞士的站會撞號）
SAME = {"S09999": "01717", "S04525": "04513", "S04524": "04511", "S05213": "850005213", "S05300": "850005300"}


# 高鐵新線：與平行傳統線差不多長，推路網時一定要保留；沒有軌跡的高速列車優先走這些
HIGH_SPEED = [
    ("Torino Stura", "Rho Fiera Milano"), ("Borgolombardo", "Reggio Emilia AV"), ("Reggio Emilia AV", "Bologna Centrale"),
    ("Bologna Mazzini", "Firenze Castello"), ("Firenze Rovezzano", "Chiusi-Chianciano Terme"),
    ("Chiusi-Chianciano Terme", "Orvieto"), ("Orte", "Sette Bagni"), ("Salone", "Napoli Afragola"),
    ("Salone", "Capua"), ("Casalnuovo", "Salerno"), ("Traccia", "Salerno"),
]
# 只有高速列車走的新線（25 kV）。來源的軌跡把 IC、夜車、EuroCity 也畫在上面，但平均時速只有 60～130 公里；
# 2026-03-07～08 傳統線施工、新線照常時，這些車也是改繞 Verona → 一律改走傳統線
FAST_KINDS = {"FR", "FA", "Italo"}
NEW_LINES = [
    ("Torino Stura", "Rho Fiera Milano"), ("Borgolombardo", "Reggio Emilia AV"), ("Reggio Emilia AV", "Bologna Centrale"),
    ("Reggio Emilia AV", "Parma"), ("Reggio Emilia AV", "Modena"),
    ("Bologna Mazzini", "Firenze Castello"), ("Salone", "Napoli Afragola"), ("Salone", "Capua"), ("Salone", "Venafro"),
]
# 走新線才會經過的站（Salone 之前那幾站是新線出羅馬時貼著走的）
NEW_ONLY = {"Reggio Emilia AV", "Roma Prenestina", "Serenissima", "Palmiro Togliatti", "Tor Sapienza", "La Rustica Città", "La Rustica Uir",
            "Salone", "Napoli Afragola"}
CASSINO = {"Colleferro-Segni-Paliano", "Anagni-Fiuggi", "Sgurgola", "Morolo", "Ferentino-Supino", "Frosinone", "Ceccano",
           "Castro-Pofi", "Ceprano-Falvaterra", "Isoletta-S. Giovanni Incarico", "Roccasecca", "Piedimonte-Villa S. Lucia-Aquino",
           "Cassino", "Fontanarosa", "Rocca d'Evandro", "Mignano di Monte Lungo", "Tora Presenzano", "Vairano", "Riardo",
           "Teano", "Pignataro Maggiore"}
EMILIA = {"Lodi", "Piacenza", "Fiorenzuola", "Fidenza", "Parma", "Reggio Emilia", "Modena", "Castelfranco Emilia"}
# 緊貼幹線的支線車站，幹線的軌跡不算經過
BESIDE = {"Reggio Via Fanti", "Reggio Mediopadana"}
# 不留的邊：平行的聯絡線、直線距離估出來的假邊（列車改走圖上的其他路）
CUT = [
    ("Calolziocorte Olginate", "Lecco Maggianico"), ("Vercurago S. Girolamo", "Lecco"), ("Rovereto", "Peschiera del Garda"),
    ("Ferrara", "Reggio Emilia AV"), ("Parma", "Reggio Emilia AV"), ("Milano Lambrate", "Rho Fiera Milano"),
    ("Milano Centrale", "Milano Rogoredo"), ("Genova Piazza Principe", "Ronco Scrivia"), ("Genova Pra", "Ronco Scrivia"),
    ("Arquata Scrivia", "Ronco Scrivia"), ("Caserta", "Benevento"), ("Capua", "Rocca d'Evandro"),
    ("Gricignano", "Napoli Afragola"), ("Gricignano", "S. Marcellino Frignano"),
    ("Firenze Castello", "Le Piagge"), ("Lastra a Signa", "S. Donnino Badia"), ("Arezzo", "Sette Bagni"),
    ("Arezzo", "Montevarchi Terranuova"),     ("Roma Nomentana", "Roma Prenestina"), ("Roma Nomentana", "Roma Termini"), ("Roma Prenestina", "Roma Tuscolana"),
    ("Roma Tuscolana", "Torricola"), ("Capannelle", "Roma Tuscolana"), ("Capannelle", "Roma Prenestina"),
    ("Capannelle", "Roma Pigneto"), ("Populonia", "S. Vincenzo"),
    ("Patti-S. Piero Patti", "Terme Vigliatore"), ("Roccapalumba-Alia", "Termini Imerese"),
    ("Palermo Centrale", "Palermo Palazzo Reale-Orleans"), ("Palermo Brancaccio", "Palermo Guadagna"),
    ("Catanzaro Lido", "Lamezia Terme Nicastro"), ("Paola", "Montalto Rose"), ("Chiasso", "Stabio"),
    ("Grugliasco", "Torino Porta Susa"), ("Piacenza", "Castelvetro"), ("Sarno", "Salerno"), ("Gorizia Centrale", "Nova Gorica"),
    ("Cassino", "Napoli Afragola"), ("Salone", "Venafro"), ("Tortona", "Arenzano"), ("Piacenza", "Reggio Emilia AV"),
    ("Modena", "Reggio Emilia AV"), ("Milano Porta Garibaldi", "Milano Lambrate"), ("Roma Pigneto", "Torricola"),
    ("Mira Mirano", "Venezia Mestre Olimpia"), ("Palermo Centrale", "Palermo Lolli"), ("Possidente", "Avigliano Lucania"),
    ("Pratola Peligna Superiore", "Sulmona"), ("Pratola Peligna", "Sulmona S. Rufina"), ("Cassino", "Napoli Centrale"),
    ("Milano Lambrate", "Milano Villapizzone"), ("Milano Lambrate", "Milano Certosa"), ("Reggio Emilia AV", "S. Nicolò"),
    ("Faenza", "Russi"),
]
# 班表推不出來的邊（公里；None＝用直線距離估）
EXTRA_EDGES = [
    ("Vercurago S. Girolamo", "Lecco Maggianico", None), ("Milano Greco Pirelli", "Milano Porta Garibaldi", 4.5),
    ("Milano Centrale", "Milano Porta Garibaldi", 5.0), ("Sarno", "Codola", None),
    ("Sulmona S. Rufina", "Sulmona", None),
    # Monza–Molteno 線中段目前由巴士代行，沒有列車
    ("Villasanta", "Buttafava", None), ("Buttafava", "Biassono-Lesmo Parco", None),
    ("Biassono-Lesmo Parco", "Macherio-Canonica", None), ("Macherio-Canonica", "Triuggio-Ponte Albiate", None),
]


def load():
    """Feed 要讀十幾秒；raw/ 與這支程式都沒變就用上次的結果。"""
    cache = RAW / "feed.pickle"
    sources = [Path(__file__), Path(__file__).parent / "station_names.json", Path(tper.__file__),
               Path(__file__).parent / "tper_stations.json", RAW / "tper_columns.json", *RAW.glob("mdb-*.zip"), *RAW.glob("*.xml.gz")]
    if cache.exists() and all(cache.stat().st_mtime > p.stat().st_mtime for p in sources if p.exists()):
        with open(cache, "rb") as f:
            return pickle.load(f)
    feed = Feed()
    with open(cache, "wb") as f:
        pickle.dump(feed, f)
    return feed


def latest(pattern):
    found = sorted(RAW.glob(pattern))
    if not found:
        raise SystemExit(f"❌ raw/ 沒有 {pattern}")
    return found[-1]


def rows(archive, name):
    with zipfile.ZipFile(archive) as z, z.open(name) as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))


def minutes(t):
    h, m, s = t.split(":")
    return int(h) * 60 + int(m) + (1 if int(s) >= 30 else 0)


def metres(a, b):
    """兩個 (經度, 緯度) 的直線距離"""
    k = 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * k, (a[1] - b[1]) * 111200)


# ---------------------------------------------------------------- 站名：Trenitalia 是全大寫，改成一般寫法
SMALL = {"di", "del", "della", "delle", "dei", "degli", "dello", "da", "in", "al", "alla", "allo", "ai", "sul", "sulla",
         "sullo", "e", "la", "le", "con", "per", "nel", "nelle", "a", "lo", "d", "dell", "sull", "all", "nell"}
NAMES = {       # 自動改寫不了的（縮寫、來源的錯字）
    "00060": "Torino Rebaudengo Fossata", "00348": "Costigliole", "01010": "Cuzzago",
    "00090": "Cirié", "05010": "Calderara-Bargellino", "12075": "Palermo Libertà",
    "05134": "S. Benedetto Sambro-Castiglione dei Pepoli", "06086": "Arezzo Pescaiola", "06950": "Firenze S. Marco Vecchio",
    "06957": "Firenze Le Cure", "07436": "Bazzano (AQ)", "08224": "Roma Nomentana", "08667": "Isoletta-S. Giovanni Incarico",
    "09036": "Valle di Maddaloni", "09042": "Acerra", "09043": "Casalnuovo", "09830": "Balvano-Ricigliano",
    "09988": "Napoli Afragola", "11003": "Bari Villaggio del Lavoratore", "11516": "Modugno", "12077": "Palermo Politeama",
    "12336": "Catania Aeroporto Fontanarossa", "14516": "Breil-sur-Roya", "14570": "Vigna Clara", "14956": "Vievola",
    "14957": "Tende", "14958": "La Brigue", "14959": "St-Dalmas-de-Tende", "14960": "Fontan-Saorge", "S01058": "Pregnana Milanese",
}
ALIAS = {"14916": "02589"}      # 只是另一個月台的：Venezia Mestre 1 號月台


def pretty(name):
    name = re.sub(r"\s+", " ", name.replace("`", "'")).strip()
    name = re.sub(r"\bC\.LE\b", "Centrale", name)
    name = re.sub(r"\b(S|SS|P|V|M|N)\.(?=\w)", r"\1. ", name)
    out = []
    for i, w in enumerate(re.split(r"([\s\-/(']+)", name)):
        if i % 2 == 0 and w:
            low = w.lower()
            w = low if i and low in SMALL else w if re.fullmatch(r"(AV|FS|HBF|[IVX]+)", w) else low[:1].upper() + low[1:]
        out.append(w)
    text = "".join(out).replace("Hbf", "Hbf")
    return re.sub(r"([aeiou])'(?=$|[ \-/])", lambda m: {"a": "à", "e": "è", "i": "ì", "o": "ò", "u": "ù"}[m[1]], text)


class Trip:
    __slots__ = ("no", "kind", "agency", "line", "dates", "calls", "paths")

    def __init__(self, no, kind, agency, line, dates, calls):
        self.no, self.kind, self.agency, self.line, self.dates, self.calls = no, kind, agency, line, dates, calls
        self.paths = [None] * (len(calls) - 1)      # 兩停靠之間經過的站（含頭尾）；None＝沒有軌跡，在路網上找


class Feed:
    """trips：calls = [(站, 到, 發)]；adj：路網圖（公尺）；name、pos：車站"""

    def __init__(self):
        self.name, self.pos, self.trips = {}, {}, []
        tracks = self._trenitalia()
        self._trenord()
        for sid, text in NAMES.items():
            if sid in self.name:
                self.name[sid] = text
            else:
                print(f"⚠️ NAMES 的 {sid} {text} 已不在班表裡")
        for text, pos in tper.stations()["stations"].items():
            self.name[tper.station_id(text)], self.pos[tper.station_id(text)] = text, tuple(pos)
        self._read_tracks(*tracks)          # 要等車站都齊了，才知道經過哪些站
        self._italo()
        self._tper()
        self.by_name = defaultdict(list)
        for sid, n in self.name.items():
            self.by_name[n].append(sid)
        self._build_graph()

    # ------------------------------------------------------------ Trenitalia
    def _trenitalia(self):
        z = latest("mdb-3569-*.zip")
        kinds = {r["route_id"]: r["route_short_name"] for r in rows(z, "routes.txt")}
        trips = {t["trip_id"]: t for t in rows(z, "trips.txt") if kinds[t["route_id"]] != "BUS"}
        calls = defaultdict(list)
        for s in rows(z, "stop_times.txt"):
            if s["trip_id"] in trips:
                calls[s["trip_id"]].append((int(s["stop_sequence"]), ALIAS.get(s["stop_id"], s["stop_id"]),
                                            minutes(s["arrival_time"]), minutes(s["departure_time"]),
                                            s["shape_dist_traveled"]))
        used = {c[1] for v in calls.values() for c in v}
        for s in rows(z, "stops.txt"):
            if s["stop_id"] in used:
                self.name[s["stop_id"]] = pretty(s["stop_name"])
                self.pos[s["stop_id"]] = (float(s["stop_lon"]), float(s["stop_lat"]))

        # 這份 GTFS 為了補近日的班次動過日曆，要用裡面附的原始日曆
        with zipfile.ZipFile(z) as f:
            original = json.loads(f.read("busone_calendar.json"))["original_calendars"]
        dates = defaultdict(set)
        for c in csv.DictReader(io.StringIO(original["calendar.txt"])):
            day, end = (datetime.datetime.strptime(c[k], "%Y%m%d").date() for k in ("start_date", "end_date"))
            while day <= end:
                if c[WEEK[day.weekday()]] == "1":
                    dates[c["service_id"]].add(day.strftime("%Y%m%d"))
                day += datetime.timedelta(1)
        for c in csv.DictReader(io.StringIO(original["calendar_dates.txt"])):
            (dates[c["service_id"]].add if c["exception_type"] == "1" else dates[c["service_id"]].discard)(c["date"])

        shapes = defaultdict(list)
        for p in rows(z, "shapes.txt"):
            shapes[p["shape_id"]].append((float(p["shape_dist_traveled"]), float(p["shape_pt_lon"]), float(p["shape_pt_lat"])))
        tracks = []
        for tid, t in trips.items():
            c = sorted(calls[tid])
            days = self._clip(dates[t["service_id"]])
            if len(c) < 2 or not days:
                continue
            trip = Trip(t["trip_short_name"], kinds[t["route_id"]], "Trenitalia", "", days, [x[1:4] for x in c])
            self.trips.append(trip)
            tracks.append((trip, t["shape_id"], [float(x[4]) if x[4] else None for x in c]))
        return tracks, shapes

    def _read_tracks(self, tracks, shapes):
        """軌跡 → 每一段經過哪些站。車站離軌道多遠因站而異，以實際停靠的車量出來的距離為準。"""
        for pts in shapes.values():
            pts.sort()
        self.bad_tracks = Counter()
        offset = defaultdict(list)
        cells = defaultdict(list)
        for sid, (x, y) in self.pos.items():
            cells[int(x * 100), int(y * 100)].append(sid)
        legs, geometry = {}, {}
        for trip, shape, dist in tracks:
            pts = shapes[shape]
            for i, (p, q) in enumerate(zip(trip.calls, trip.calls[1:])):
                if dist[i] is None or dist[i + 1] is None or dist[i + 1] - dist[i] < 1:
                    continue
                speed = (dist[i + 1] - dist[i]) / 1000 / (max(q[1] - p[2], 1) / 60)
                if speed > (330 if trip.kind.startswith("F") else 220) and dist[i + 1] - dist[i] > 15000:
                    self.bad_tracks[self.name[p[0]], self.name[q[0]], round(speed)] += 1     # 軌跡繞錯路，不用
                    continue
                key = (p[0], q[0], shape, dist[i], dist[i + 1])
                legs.setdefault(key, []).append((trip, i))
        for key in legs:
            a, b, shape, lo, hi = key
            pts = [p for p in shapes[shape] if lo - 1 <= p[0] <= hi + 1]
            sign = (a, b, round(hi - lo, -1), len(pts), tuple(round(x, 4) for p in pts[1:-1:9] for x in p[1:]))
            geometry.setdefault(sign, []).append(key)
        near = {}
        for sign, keys in geometry.items():
            a, b, shape, lo, hi = keys[0]
            pts = [p for p in shapes[shape] if lo - 1 <= p[0] <= hi + 1]
            near[sign] = hits = self._stations_along(pts, cells)
            for s in (a, b):
                if s in hits:
                    offset[s].append(hits[s][0])
        reach = {s: min(250, statistics.median(v) + 45) for s, v in offset.items()}
        self.track_km = defaultdict(list)
        for sign, keys in geometry.items():
            a, b, _, lo, hi = keys[0]
            inner = sorted((at, s) for s, (off, at) in near[sign].items()
                           if s not in (a, b) and self.name[s] not in BESIDE and off <= reach.get(s, 150 if s.startswith("ER_") else 60) and lo + 200 < at < hi - 200)
            names = {self.name[s] for s in (a, b)} | {self.name[s] for _, s in inner}
            if names & CASSINO and ({"Salone", "Napoli Afragola"} & names):     # 羅馬–那不勒斯新線貼著傳統線走
                if names & {"Anagni-Fiuggi", "Sgurgola"} or {self.name[a], self.name[b]} & CASSINO:
                    continue
                inner = [x for x in inner if self.name[x[1]] not in CASSINO]
            if "Reggio Emilia AV" in names:                                     # 米蘭–波隆那新線貼著傳統線走
                inner = [x for x in inner if self.name[x[1]] not in EMILIA and not x[1].startswith("ER_")]
            path = (a, *(s for _, s in inner), b)
            at = [lo, *(x for x, _ in inner), hi]
            for u, v, d in zip(path, path[1:], (y - x for x, y in zip(at, at[1:]))):
                self.track_km[tuple(sorted((u, v)))].append(d)
            for k in keys:
                for trip, i in legs[k]:
                    trip.paths[i] = path

    def _stations_along(self, pts, cells):
        out = {}
        for (d1, x1, y1), (d2, x2, y2) in zip(pts, pts[1:]):
            k = 111320 * math.cos(math.radians(y1))
            ex, ey = (x2 - x1) * k, (y2 - y1) * 111200
            size = ex * ex + ey * ey
            for cx in range(int(min(x1, x2) * 100) - 1, int(max(x1, x2) * 100) + 2):
                for cy in range(int(min(y1, y2) * 100) - 1, int(max(y1, y2) * 100) + 2):
                    for s in cells.get((cx, cy), ()):
                        px, py = (self.pos[s][0] - x1) * k, (self.pos[s][1] - y1) * 111200
                        f = min(1, max(0, (px * ex + py * ey) / size)) if size else 0
                        off = math.hypot(px - f * ex, py - f * ey)
                        if off < 400 and off < out.get(s, (999, 0))[0]:
                            out[s] = (off, d1 + f * (d2 - d1))
        return out

    # ------------------------------------------------------------ Trenord
    def _trenord(self):
        z = latest("mdb-855-*.zip")
        lines = {r["route_id"]: r for r in rows(z, "routes.txt")}
        trips = {t["trip_id"]: t for t in rows(z, "trips.txt") if lines[t["route_id"]]["route_type"] == "2"}
        calls = defaultdict(list)
        for s in rows(z, "stop_times.txt"):
            if s["trip_id"] in trips:
                calls[s["trip_id"]].append((int(s["stop_sequence"]), s["stop_id"], minutes(s["arrival_time"]),
                                            minutes(s["departure_time"])))
        used = {c[1] for v in calls.values() for c in v}
        self.code = {}
        for s in rows(z, "stops.txt"):
            sid = s["stop_id"]
            if sid not in used:
                continue
            pos = (float(s["stop_lon"]), float(s["stop_lat"]))
            other = SAME.get(sid, sid[1:])
            self.code[sid] = other if other in self.pos and metres(pos, self.pos[other]) < 1500 else sid
            if self.code[sid] == sid:
                self.pos[sid] = pos
                self.name[sid] = pretty(s["stop_name"])
        dates = defaultdict(set)
        for c in rows(z, "calendar_dates.txt"):
            dates[c["service_id"]].add(c["date"])
        for tid, t in trips.items():
            days = self._clip(dates[t["service_id"]])
            c = [(self.code[x[1]], x[2], x[3]) for x in sorted(calls[tid])]
            no = t["trip_short_name"].split(" - ")[-1].strip()
            if days and len(c) > 1 and not no.endswith("A"):        # 尾碼 A 是代行巴士（Autobus）
                line = lines[t["route_id"]]["route_short_name"]
                self.trips.append(Trip(no, re.match(r"[A-Z]+", line)[0], "Trenord", line, days, c))

    # ------------------------------------------------------------ Italo
    def _italo(self):
        root = ET.fromstring(gzip.open(latest("IT-IT-ITALO_L1_*.xml.gz")).read())
        find = lambda tag: root.iter(NETEX + tag)
        ref = lambda e, tag: e.find(f".//{NETEX}{tag}").get("ref")
        stop = {}
        for e in find("ScheduledStopPoint"):
            if e.findtext(NETEX + "Name").upper().endswith("BUS"):      # Itabus／Italobus 的接駁站
                stop[e.get("id")] = None
                continue
            pos = tuple(float(e.find(f".//{NETEX}{k}").text) for k in ("Longitude", "Latitude"))
            d, sid = min((metres(pos, p), s) for s, p in self.pos.items() if not s.startswith("ER_"))
            if d > 700:
                raise SystemExit(f"❌ Italo 的 {e.findtext(NETEX + 'Name')} 對不到車站（最近的在 {d:.0f} 公尺外）")
            stop[e.get("id")] = sid
        periods = {e.get("id"): (e.findtext(NETEX + "FromDate")[:10], e.findtext(NETEX + "ValidDayBits"))
                   for e in find("UicOperatingPeriod")}
        dates = defaultdict(set)
        for e in find("DayTypeAssignment"):
            start, bits = periods[ref(e, "OperatingPeriodRef")]
            start = datetime.date.fromisoformat(start)
            dates[ref(e, "DayTypeRef")] |= {(start + datetime.timedelta(i)).strftime("%Y%m%d")
                                            for i, b in enumerate(bits) if b == "1"}
        point = {e.get("id"): (int(e.get("order")), ref(e, "ScheduledStopPointRef")) for e in find("StopPointInJourneyPattern")}
        records = defaultdict(list)
        for e in find("ServiceJourney"):
            calls = []
            for p in e.iter(NETEX + "TimetabledPassingTime"):
                order, where = point[ref(p, "StopPointInJourneyPatternRef")]
                times = {k: p.findtext(NETEX + k + "Time") for k in ("Arrival", "Departure")}
                day = {k: 1440 * int(p.findtext(NETEX + k + "DayOffset") or 0) for k in times}
                t = {k: minutes(v[:8]) + day[k] for k, v in times.items() if v}
                calls.append((order, where, t.get("Arrival", t.get("Departure")), t.get("Departure", t.get("Arrival"))))
            calls = [[stop[w], a, d] for _, w, a, d in sorted(calls)]
            for x, y in zip(calls, calls[1:]):          # 接駁巴士到站、離站的時刻不算列車的
                if x[0] is None:
                    y[1] = y[2]
                if y[0] is None:
                    x[2] = x[1]
            calls = [tuple(x) for x in calls if x[0]]
            days = self._clip(set().union(*(dates[x.get("ref")] for x in e.iter(NETEX + "DayTypeRef"))))
            if not days or len(calls) < 2:
                continue
            # 車次在路線代號裡：9959_#7、1063_9959_#7（10xx 是接駁巴士）。8970_9904_#1 是轉乘組合，不是一班車：
            # 在停最久的那站換車，拆回兩班
            code = e.get("id").split(":")[-1].split("--")[0].split("-")
            no = [x for x in code if len(x) == 4 and not x.startswith("10")] or code[:1]
            if len(no) == 1 or len(calls) < 3:
                records[no[0]].append((days, calls))
            else:
                k = max(range(1, len(calls) - 1), key=lambda i: calls[i][2] - calls[i][1])
                s, arr, dep = calls[k]
                records[no[0]].append((days, calls[:k] + [(s, arr, arr)]))
                records[no[1]].append((days, [(s, dep, dep)] + calls[k + 1:]))
        # 同一車次當天有好幾筆（只列部分區間的票）→ 合成一班
        self.odd = Counter()
        for no, items in records.items():
            groups = defaultdict(set)
            for d in set().union(*(x[0] for x in items)):
                groups[frozenset(i for i, x in enumerate(items) if d in x[0])].add(d)
            merged = defaultdict(set)
            for which, days in groups.items():
                at = {}
                for i in sorted(which, key=lambda i: -len(items[i][1])):
                    c = items[i][1]
                    for k, (s, arr, dep) in enumerate(c):
                        old = at.setdefault(s, [arr, dep])
                        if max(abs(old[0] - arr), abs(old[1] - dep)) > 40:
                            self.odd[no, self.name[s]] += 1
                        old[0], old[1] = min(old[0], arr), max(old[1], dep)
                calls = sorted(((s, x, y) for s, (x, y) in at.items()), key=lambda c: (c[1], c[2]))
                if any(q[1] < p[2] for p, q in zip(calls, calls[1:])):
                    self.odd[no, "時刻交錯"] += 1
                    calls = max((items[i][1] for i in which), key=len)
                merged[tuple(calls)] |= days
            for calls, days in merged.items():
                calls = list(calls)
                # 來源偶有一天多出一個不相干的站（9978 在 Padova 與 Ferrara 之間停 Roma）→ 前後都快得不可能的不收
                far = lambda p, q: metres(self.pos[p[0]], self.pos[q[0]]) / 1000 > 350 / 60 * max(q[1] - p[2], 1)
                calls = [c for k, c in enumerate(calls) if not (0 < k < len(calls) - 1 and far(calls[k - 1], c) and far(c, calls[k + 1]))]
                self.trips.append(Trip(no, "Italo", "Italo", "", frozenset(days), list(calls)))

    # ------------------------------------------------------------ Trenitalia Tper
    def _tper(self):
        ids = {n: s for s, n in self.name.items()}
        known = defaultdict(list)
        for t in self.trips:
            known[t.no].append(t)
        for no, days, calls in tper.trains(lambda c: c["tper"] and c["kind"][0] != "0"):        # 0＝代行巴士
            days = self._clip(d.strftime("%Y%m%d") for d in days)
            calls = [(ids[s], a, b) for s, a, b in calls]
            for t in known.get(no, ()):                 # 少數幾班 Trenitalia 的 GTFS 也有
                if len({(s, b) for s, _, b in calls} & {(s, b) for s, _, b in t.calls}) > 1:
                    days -= t.dates
            if days:
                self.trips.append(Trip(no, "REG", "Trenitalia Tper", "", days, calls))

    # ------------------------------------------------------------ 路網圖
    def _build_graph(self):
        """由短到長放進相鄰的站；兩站之間已有差不多長的路，表示中間有沒認出來的通過站，不另外加邊。"""
        pairs = {k: (0, statistics.median(v)) for k, v in self.track_km.items()}
        for t in self.trips:
            for (a, *_), (b, *_), path in zip(t.calls, t.calls[1:], t.paths):
                key = tuple(sorted((a, b)))
                if path is None and a != b and key not in pairs:
                    pairs[key] = (1, metres(self.pos[a], self.pos[b]) * 1.05)      # 沒有軌跡，用直線距離估
        def ids(a, b):
            for n in (a, b):
                if len(self.by_name.get(n, ())) != 1:
                    raise SystemExit(f"❌ 修正表的站名對不到：{n}")
            return tuple(sorted((self.by_name[a][0], self.by_name[b][0])))
        self.fast = {ids(*e) for e in HIGH_SPEED}
        for a, b, km in EXTRA_EDGES:
            k = ids(a, b)
            pairs[k] = (0, km * 1000 if km else metres(self.pos[k[0]], self.pos[k[1]]) * 1.05)
        keep = self.fast | {ids(a, b) for a, b, _ in EXTRA_EDGES}
        if keep - set(pairs):
            raise SystemExit(f"❌ 沒有列車走的高鐵線：{[[self.name[x] for x in k] for k in keep - set(pairs)]}")
        for e in CUT:
            if pairs.pop(ids(*e), None) is None:
                print(f"⚠️ CUT 的 {e} 本來就沒有")
        self.adj = defaultdict(dict)
        self.skipped = {}
        for (a, b), (guess, d) in sorted(pairs.items(), key=lambda x: (x[1][1], x[0])):
            found = None if (a, b) in keep else self.shortest(a, b, d * (1.3 if guess else 1.04) + 400)
            if found:
                self.skipped[a, b] = (d, found)
            else:
                self.adj[a][b] = self.adj[b][a] = d
        self.guess = {k for k, v in pairs.items() if v[0]}
        self.new = {ids(*e) for e in NEW_LINES}
        self._leave_new_lines()

    def _leave_new_lines(self):
        """不是高速列車卻畫在新線上的，只把那一段換成傳統線，其餘照來源的軌跡。"""
        on_new = lambda path: any(tuple(sorted(e)) in self.new for e in zip(path, path[1:]))
        for t in self.trips:
            if t.kind in FAST_KINDS:
                continue
            for i, old in enumerate(t.paths):
                if not old or not on_new(old):
                    continue
                keep = [x for k, x in enumerate(old) if k in (0, len(old) - 1) or self.name[x] not in NEW_ONLY]
                path = keep[:1]
                for a, b in zip(keep, keep[1:]):
                    known = b in self.adj[a] and tuple(sorted((a, b))) not in self.new
                    path += (b,) if known else self.route(a, b, False)[1:]
                if len(set(path)) < len(path):                  # 折返：整段重找
                    path = self.route(old[0], old[-1], False)
                t.paths[i] = tuple(path)

    @lru_cache(maxsize=None)
    def route(self, a, b, fast):
        """沒有軌跡的區間 a→b 走的路；fast＝高速列車，優先走新線（不然里程差不多的傳統線也可能中選），其他車不走新線。"""
        found = self.shortest(a, b, fast=fast, avoid=() if fast else self.new)
        return found and found[1]

    def shortest(self, a, b, limit=math.inf, fast=False, avoid=()):
        best, heap = {}, [(0.0, a, (a,))]
        while heap:
            d, n, path = heapq.heappop(heap)
            if n == b:
                return d, path
            if n in best:
                continue
            best[n] = d
            for m, w in self.adj[n].items():
                if avoid and tuple(sorted((n, m))) in avoid:
                    continue
                if fast and tuple(sorted((n, m))) in self.fast:
                    w *= 0.75
                if m not in best and d + w <= limit:
                    heapq.heappush(heap, (d + w, m, path + (m,)))
        return None

    @staticmethod
    def _clip(days):
        return frozenset(d for d in days if FIRST <= d <= LAST)
