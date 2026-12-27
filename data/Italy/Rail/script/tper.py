"""raw/tper_columns.json（見 tper_pdf.py）→ Trenitalia Tper 的列車。"""
import datetime
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "raw"
START, END = datetime.date(2026, 12, 13), datetime.date(2027, 6, 12)      # 這份時刻表的有效期間
ALL = frozenset(START + datetime.timedelta(i) for i in range((END - START).days + 1))
HOLIDAYS = {datetime.date(*d) for d in ((2026, 12, 25), (2026, 12, 26), (2027, 1, 1), (2027, 1, 6), (2027, 3, 28), (2027, 3, 29),
                                        (2027, 4, 25), (2027, 5, 1), (2027, 6, 2))}
WEEKDAYS = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")
WD = "|".join(WEEKDAYS)

festivi = frozenset(d for d in ALL if d.weekday() == 6 or d in HOLIDAYS)
feriali = ALL - festivi
eve = frozenset(d for d in feriali if d + datetime.timedelta(1) in festivi or d + datetime.timedelta(1) in HOLIDAYS)
after = frozenset(d for d in feriali if d - datetime.timedelta(1) in festivi)
workdays = frozenset(d for d in feriali if d.weekday() != 5)
SYMBOL = {"feriali": feriali, "festivi": festivi, "A": workdays, "B": frozenset(d for d in ALL if d.weekday() != 5),
          "C": frozenset(d for d in ALL if d.weekday() == 5) | festivi}

SELECTOR = re.compile(rf"nei lavorativi escluso il sabato|nei lavorativi (?:pre|post)-+ ?festivi|nei lavorativi|nei festivi"
                      rf"|dal(?:la)? (?:{WD}) al(?:la)? (?:{WD})|(?:il |la )?(?:{WD})\b")
PERIOD = re.compile(r"dal (\d+/\d+) al (\d+/\d+)|fino al (\d+/\d+)|dal (\d+/\d+)|il (\d+/\d+)")


def day(text):
    d, m = map(int, text.split("/"))
    return datetime.date(2026 if m > 6 else 2027, m, d)


def selected(text):
    if "escluso" in text:
        return workdays
    if "pre-" in text or "post-" in text:
        return eve if "pre-" in text else after
    if text in ("nei lavorativi", "nei festivi"):
        return feriali if "lav" in text else festivi
    names = [WEEKDAYS.index(w) for w in re.findall(WD, text)]
    if len(names) == 2:
        a, b = names
        names = [(a + i) % 7 for i in range((b - a) % 7 + 1)]
    return frozenset(d for d in ALL if d.weekday() in names)


def period(m):
    a, b, until, since, one = m.groups()
    lo, hi = (day(a), day(b)) if a else (START, day(until)) if until else (day(since), END) if since else (day(one),) * 2
    return frozenset(d for d in ALL if lo <= d <= hi)


@lru_cache(None)
def clause(text):
    """「il sabato e nei festivi dal 28/3 nonché il 5/4; …」→ 日期集合。看不懂的字會報錯。"""
    out = frozenset()
    for piece in text.split(";"):
        for k, part in enumerate(piece.split("nonché")):
            who = [selected(m[0]) for m in SELECTOR.finditer(part)]
            rest = SELECTOR.sub(" ", part)
            when = [period(m) for m in PERIOD.finditer(rest)]
            rest = re.sub(r"\be\b|[,. ]", "", PERIOD.sub(" ", rest))
            if rest or not (who or when):
                raise ValueError(f"註腳看不懂：{text!r}（剩下 {rest!r}）")
            days = frozenset().union(*who) if who else ALL
            out |= days & frozenset().union(*when) if when else days
    return out


def running(notes, symbols):
    """註腳與符號 → 行駛日。符號 ~（定期行駛）只表示要看註腳。"""
    days = ALL
    marks = {s for s in symbols if s in SYMBOL}
    if len(marks) == 1:
        days = SYMBOL[marks.pop()]
    for note in notes:
        for verb, text in re.findall(r"(Si effettua|Sospeso) ([^.]*)", note):
            days = days & clause(text.strip()) if verb == "Si effettua" else days - clause(text.strip())
    return days


@lru_cache(None)
def columns():
    out = json.loads((RAW / "tper_columns.json").read_text(encoding="utf-8"))
    for c in out:
        c["days"] = running(c["notes"], [x[4] for x in c["calls"]])
        c["marks"] = {x[4] for x in c["calls"]} - {"", "~"}
        c["tper"] = any("Trenitalia Tper" in n for n in c["notes"])
    return out


def stations():
    """tper_stations.json：alias＝PDF 的站名 → 我們的站名；stations＝其他資料沒有的車站（座標取自 OpenStreetMap）"""
    return json.loads((Path(__file__).parent / "tper_stations.json").read_text(encoding="utf-8"))


def station_id(name):
    return "ER_" + re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")


def passes(column, alias):
    """一欄 → {站名: [到, 發]}，跨午夜往後加一天。某些日子才停的站（Ferma a …）另外回傳。"""
    out, last = {}, None
    for name, mark, _, time, _, _ in column["calls"]:
        if time is None:
            continue
        while last is not None and time < last - 720:
            time += 1440
        last = time
        name = re.sub(r"^\d+ | \d+$", "", name)         # 里程或「見某時刻表」的數字
        name = alias.get(name, name)
        if name in out:
            out[name][1] = time
        else:
            out[name] = [time, time]
    some = {}
    for note in column["notes"]:
        for name, text in re.findall(r"Ferma a (.+?) ((?:dal|il|nei|fino|la) [^.]*)", note):
            some[alias.get(name, name)] = clause(text.strip())
    return out, some


def trains(wanted, odd=None):
    """→ [(車次, 日期集合, [(站名, 到, 發)])]。同一班車分散在好幾個時刻表、不同日期有不同的欄，逐日合起來。"""
    alias = stations()["alias"]
    odd = Counter() if odd is None else odd
    by_no = defaultdict(list)
    for c in columns():
        if wanted(c) and c["calls"]:
            by_no[c["no"]].append((c["days"], *passes(c, alias)))
    result = []
    for no, parts in by_no.items():
        groups = defaultdict(set)
        for d in frozenset().union(*(p[0] for p in parts)):
            which = tuple(i for i, p in enumerate(parts) if d in p[0])
            skip = frozenset(s for i in which for s, days in parts[i][2].items() if d not in days)
            groups[which, skip].add(d)
        merged = defaultdict(set)
        for (which, skip), days in groups.items():
            rest = sorted((parts[i][1] for i in which), key=len, reverse=True)
            calls = {s: list(t) for s, t in rest.pop(0).items()}
            while rest:         # 先接有共同車站的，才知道要不要加一天
                k = next((k for k, p in enumerate(rest) if p.keys() & calls.keys()), 0)
                part = rest.pop(k)
                same = part.keys() & calls.keys()
                shift = 0
                if same:
                    s = min(same)
                    shift = 1440 * round((calls[s][1] - part[s][1]) / 1440)
                for s, (arr, dep) in part.items():
                    arr, dep = arr + shift, dep + shift
                    old = calls.setdefault(s, [arr, dep])
                    if abs(old[0] - arr) > 15 and abs(old[1] - dep) > 15:
                        odd[no, s] += 1
                    old[0], old[1] = min(old[0], arr), max(old[1], dep)
            calls = tuple((s, *t) for s, t in sorted(calls.items(), key=lambda x: x[1]) if s not in skip)
            if min(c[1] for c in calls) < 0:
                calls = tuple((s, a + 1440, b + 1440) for s, a, b in calls)
            if len(calls) > 1:
                merged[calls] |= days
        result += [(no, frozenset(days), calls) for calls, days in merged.items()]
    return result
