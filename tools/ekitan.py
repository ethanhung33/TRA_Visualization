#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ekitan.py — 駅探 (ekitan.com) 時刻表的共用爬蟲與轉換（日本線）

最早寫在 data/Japan/JR_Central/script/，抽出供 JR 東海・IRいしかわ・あいの風とやま・
ハピラインふくい 等系統共用。資料源細節（端點、tx=列車番号、dw=平日/休日、運転日）
見 data/Japan/JR_Central/CLAUDE.md。

用法（各系統 script/timetable.py、convert_timetable.py）：
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
    import ekitan
    ekitan.scrape(JSON_DIR, {"58700": "IRいしかわ鉄道"})          # → raw_timetable.json
    ekitan.configure(other_operators={...}, other_paths={...})     # → is_other 歸屬
    ekitan.convert_system(JSON_DIR)                                # → timetable_*.json
"""
import re
import sys
import json
import time
import argparse
import threading
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).parent))
from jp_station_name import clean_station_name   # noqa: E402
from interpolate_passes import PassInterpolator   # noqa: E402

BASE = "https://ekitan.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
INTERVAL = 2.0           # 全線程共用的請求最小間隔（秒）；0.25 連抓約三千頁後會被回 403
COOLDOWNS = (60, 180, 600)   # 被 403/429 擋下時全體停等的秒數；用完仍被擋就中止（進度已存檔）
DAYS = {"weekday": "0", "holiday": "2"}
PUBLISHED_UNTIL = date(2027, 2, 28)     # JR 目前公布臨時列車的最後一天；公布下一季後更新
HOLIDAYS_JSON = Path(__file__).resolve().parents[1] / "data/Japan/holidays.json"

# 轉換設定（configure() 覆寫）
CFG = {
    "station_to_operator": {},     # 他社站名 → operator 名（is_other 段的 system_name）
    "other_paths": {},             # operator 名 → system_path（底部面板可點過去）
    "generic_types": {"普通", "快速", "区間快速", "新快速", "特別快速", "ホームライナー", "臨時", "急行",
                      "区間急行", "快速急行", "準急"},
    "skip_types": {"のぞみ", "ひかり", "こだま", "かがやき", "はくたか", "つるぎ", "あさま"},
    "skip_tx": (),                 # 這些開頭的 tx 不收（他社站頁上的同一班車，番号不同）
    "label_fn": None,              # 自訂種別標籤 (raw train) → str
}


def configure(other_operators=None, other_paths=None, generic_types=None,
              skip_types=None, label_fn=None, skip_tx=()):
    if other_operators is not None:
        CFG["station_to_operator"] = {st: op for op, sts in other_operators.items() for st in sts}
    if other_paths is not None:
        CFG["other_paths"] = dict(other_paths)
    if generic_types is not None:
        CFG["generic_types"] = set(generic_types)
    if skip_types is not None:
        CFG["skip_types"] = set(skip_types)
    CFG["label_fn"] = label_fn
    CFG["skip_tx"] = tuple(skip_tx)


def neighbor_stations(json_dir, neighbors):
    """相鄰系統的 topology.json → configure() 用的 {operator 名: 站名}，不必手寫站名清單。

    neighbors = [(operator 名, "data/Japan/<系統>/"[, {路段 id}])]：先列的優先，自家的站不算；
    路網大、同名站多的公司（JR）用第三項限定路段。
    """
    taken = {st["name"] for seg in json.load(open(Path(json_dir) / "topology.json", encoding="utf-8"))["segments"]
             for st in seg["stations"]}
    out = {}
    for name, path, *only in neighbors:
        segs = json.load(open(Path(__file__).resolve().parents[1] / path / "json/topology.json", encoding="utf-8"))["segments"]
        out[name] = {clean_station_name(st["name"]) for seg in segs if not only or seg["id"] in only[0]
                     for st in seg["stations"]} - taken
        taken |= out[name]
    return out


# ============================================================ 爬蟲
SESSION = requests.Session()
SESSION.headers.update(HEADERS)
_lock = threading.Lock()
_next = [0.0]
FAILS = []


class Blocked(RuntimeError):
    """站方拒絕存取：不再送出請求，等一段時間後重跑（會接續）。"""


_blocks = [0, 0.0]       # [連續被擋次數, 本次停等的結束時間]


def _on_block():
    """全線程一起停等；同一波被擋的其他線程不重複計次。"""
    with _lock:
        now = time.monotonic()
        if now < _blocks[1]:
            return
        if _blocks[0] >= len(COOLDOWNS):
            _blocks[0] = len(COOLDOWNS) + 1
            raise Blocked("駅探持續回 403/429，已中止；稍後重跑會接續進度")
        wait = COOLDOWNS[_blocks[0]]
        _blocks[0] += 1
        _blocks[1] = _next[0] = now + wait
        print(f"  ⏸️ 被站方限制，停等 {wait} 秒", flush=True)


def get(url):
    errors = 0
    while errors < 4:
        if _blocks[0] > len(COOLDOWNS):        # 已中止：還在排隊的請求也不再送出
            raise Blocked("駅探持續回 403/429，已中止；稍後重跑會接續進度")
        with _lock:
            now = time.monotonic()
            slot = max(now, _next[0])
            _next[0] = slot + INTERVAL
        if slot > now:
            time.sleep(slot - now)
        if time.monotonic() < _blocks[1]:      # 排隊期間別的線程被擋 → 重新排隊
            continue
        try:
            r = SESSION.get(url, timeout=30)
        except requests.RequestException:
            errors += 1
            time.sleep(3)
            continue
        if r.status_code == 200:
            _blocks[0] = 0
            return r.text
        if r.status_code in (403, 429):
            _on_block()
            continue
        if r.status_code < 500:
            break
        errors += 1
        time.sleep(3)
    FAILS.append(url)
    return None


class PageCache:
    """邊抓邊存的進度檔（*.partial.jsonl，不進 git）：中斷後三天內重跑直接沿用，完成後 done() 刪除。"""

    def __init__(self, path):
        self.path, self.data, self.lock = path, {}, threading.Lock()
        path.parent.mkdir(exist_ok=True)
        if path.exists() and time.time() - path.stat().st_mtime > 3 * 86400:
            path.unlink()
        if path.exists():
            for line in open(path, encoding="utf-8"):
                try:
                    key, value = json.loads(line)
                except ValueError:                 # 空行，或中斷時寫到一半的最後一行
                    continue
                self.data[key] = value
            print(f"↩️ 接續上次進度：已有 {len(self.data)} 頁", flush=True)
        self.log = open(path, "a", encoding="utf-8")
        self.log.write("\n")

    def fetch(self, key, fn):
        if key in self.data:
            return self.data[key]
        value = fn()
        if value:
            value = json.loads(json.dumps(value))   # 與接續時讀回的型別一致
            with self.lock:
                self.data[key] = value
                self.log.write(json.dumps([key, value], ensure_ascii=False) + "\n")
                self.log.flush()
        return value

    def done(self):
        self.log.close()
        self.path.unlink()


def raw_dir(json_dir):
    """json/ → 同系統的 raw/（爬下來的原始資料放這裡，備份見 tools/raw_data.py）"""
    folder = Path(json_dir).parent / "raw"
    folder.mkdir(exist_ok=True)
    return folder


def topo_names(json_dir):
    topo = json.load(open(Path(json_dir) / "topology.json", encoding="utf-8"))
    return {clean_station_name(st["name"]) for seg in topo["segments"] for st in seg["stations"]}


def direction_links(line_id, names):
    return [path for _, path in named_direction_links(line_id, names)]


def named_direction_links(line_id, names):
    """路線頁 → [(站名, 方向頁路徑)]，只取 names 內的站。"""
    html = get(f"{BASE}/timetable/railway/line/{line_id}")
    if not html:
        return []
    soup = BeautifulSoup(html, "html.parser")
    out, cur = [], None
    for a in soup.select("a[href]"):
        h = a["href"]
        if "/railway/station/" in h:
            cur = clean_station_name(a.get_text(strip=True))
        elif "/railway/line-station/" in h and cur in names:
            out.append((cur, h.split("?")[0]))
    return out


def train_links(ls_path, dw):
    html = get(f"{BASE}{ls_path}?dw={dw}")
    if not html:
        return []
    return set(re.findall(r'(/timetable/railway/train\?[^"\']+)', html))


def train_labels(ls_path, dw):
    """方向頁 → [(列車頁網址, 該站發車分鐘, 該站標示的種別)]。

    列車頁只寫始發時的種別；途中變更種別的車（快速→特急はしだて）要靠各站方向頁的
    data-tr-type 才知道在哪裡變。
    """
    html = get(f"{BASE}{ls_path}?dw={dw}")
    if not html:
        return []
    out = []
    for a in BeautifulSoup(html, "html.parser").select("a[href*='/railway/train?']"):
        li = a.find_parent("li")
        dep = re.search(r"departure=(\d{2})(\d{2})", a["href"])
        out.append((a["href"], int(dep.group(1)) * 60 + int(dep.group(2)) if dep else None,
                    (li.get("data-tr-type") or "").strip() if li else ""))
    return out


def station_page(path, dw=0, dt=None):
    """方向頁 → [[tx, 發車分鐘, 種別, 行先, 列車頁網址]]。一頁就含兩個方向，每站抓一頁即可。
    dt：指定日期（date）；網址同時有 dw 時站方會忽略 dt，所以只帶其中一個。"""
    html = get(f"{BASE}{path}?" + (f"dt={dt:%Y%m%d}" if dt else f"dw={dw}"))
    if not html:
        return []
    out = []
    for a in BeautifulSoup(html, "html.parser").select("a[href*='/railway/train?']"):
        li = a.find_parent("li")
        h, m = re.search(r"departure=(\d{2})(\d{2})", a["href"]).groups()
        out.append([re.search(r"tx=([^&]+)", a["href"])[1], int(h) * 60 + int(m),
                    (li.get("data-tr-type") or "").strip(), (li.get("data-dest") or "").strip(), a["href"]])
    return out


def collect_lines(pages, lines, names, dates=None):
    """每條線每站一頁 × 平日/休日，以 tx 串出整班車的發車時刻（不必逐班抓列車頁）。

    lines = {lineId: 線名}，只掃 names 內的站。
    dates = {day: date} 時改抓指定日期的班表：平日／休日頁只是某一個代表日，碰到臨時班表的日子就不能用。
    → {day: {"線名|tx": {line, dest, url, deps: [(分, 站, 種別)]}}}；3:00 以前算前一天深夜。
    共用軌道的站頁會混入別家公司的車（成田スカイアクセス線的北総車），tx 開頭不是該線 lineId（去掉最後一碼）的不收。
    """
    trains = {day: {} for day in dates or DAYS}
    for lid, line in lines.items():
        first = {}
        for name, p in pages.fetch(f"line|{lid}", lambda: named_direction_links(lid, names)) or []:
            first.setdefault(name, p)
        n = Counter()
        for day in trains:
            dt, dw = dates and dates[day], DAYS[day]
            for name, p in first.items():
                key = f"{p}|{dt:%Y%m%d}" if dt else f"{p}|{dw}"
                for tx, dep, typ, dest, url in pages.fetch(key, lambda: station_page(p, dw, dt)) or []:
                    if not tx.startswith(lid[:-1]):
                        n["別家"] += 1
                        continue
                    t = trains[day].setdefault(f"{line}|{tx}", {"line": line, "dest": dest, "url": url, "deps": []})
                    t["deps"].append((dep + 1440 if dep < 180 else dep, name, typ))
                    n[day] += 1
        print(f"  {line}：{len(first)} 站，發車 平日 {n['weekday']}／休日 {n['holiday']}｜別家公司 {n['別家']}", flush=True)
    for ts in trains.values():
        for t in ts.values():
            t["deps"].sort()
    return trains


TIME_RE = re.compile(r"(\d{1,2}):(\d{2})(着|発)")


def parse_train(html):
    soup = BeautifulSoup(html, "html.parser")
    title = soup.select_one(".ek-onetrain-title-inner") or soup
    lines = [t for t in title.get_text("\n", strip=True).split("\n") if t]
    head = next((t for t in lines if "始発" in t), "")
    kind = next((t for t in lines if t.endswith("行き")), "")
    typ, _, dest = kind.partition("　")
    # 運転日（臨時/季節列車才有，如「11月22日運転」「土曜・休日運転」）
    all_lines = [x for x in soup.get_text("\n", strip=True).split("\n") if x]
    opday = all_lines[all_lines.index("運転日") + 1] if "運転日" in all_lines[:-1] else ""
    stops = []
    for nm in soup.select("td.td-station-name"):
        tr = nm.find_parent("tr")
        tcell = tr.select_one("td.td-dep-and-arr-time") if tr else None
        arr = dep = None
        for h, m, k in TIME_RE.findall(tcell.get_text(" ", strip=True) if tcell else ""):
            v = int(h) * 60 + int(m)
            if k == "着":
                arr = v
            else:
                dep = v
        stops.append([nm.get_text(strip=True), arr, dep])
    return {"type": typ.strip(), "dest": dest.replace("行き", "").strip(),
            "line": head.split("　")[0], "opday": opday, "stops": stops}


def same_timeline(trains):
    """各站時刻完全相同的車（跨線直通在兩條路線各列一次、變更番号的車列兩個 tx）→ 分組。"""
    groups = defaultdict(list)
    for t in trains:
        groups[json.dumps(t["stops"], ensure_ascii=False)].append(t)
    return groups.values()


def prune_labels(trains, names):
    """labels 只留給途中變更種別、變更番号，或只列在部分車站（併結的一方）的車，其餘刪掉以免檔案過大。"""
    by_no = defaultdict(set)
    for t in trains:
        by_no[(t["no"], json.dumps(t["stops"]))].update(t["labels"])
    for group in same_timeline(trains):
        kinds = {lab for t in group for lab in (t["type"], *t["labels"].values())}
        if len(kinds) > 1 or len({t["no"] for t in group}) > 1:
            continue
        for t in group:
            listed = by_no[(t["no"], json.dumps(t["stops"]))]
            if all(str(d % 1440) in listed for n, _, d in t["stops"][:-1]
                   if d is not None and clean_station_name(n) in names):
                del t["labels"]


def scan_dates(json_dir, LINES, names=None, workers=4, until=None,
               raw_name="raw_timetable.json", out_name="raw_dates.json"):
    """逐日掃描（?dt=YYYYMMDD）→ 每班車實際行駛的日期，並補抓平日/休日頁沒列的臨時列車。

    平日/休日頁只列某一個代表日，其他日子的臨時車完全不會出現。這裡用 raw_name 現有的列車
    算出「每班車至少從其中一站發車」的最少車站，逐日掃這些站的所有方向頁。
    輸出 {"dates": [...], "run": {tx: "1101…"（對應 dates）}, "extra": [原本沒有的列車]}。
    """
    json_dir, raw_path = Path(json_dir), raw_dir(json_dir)
    if until is None:
        until = PUBLISHED_UNTIL if PUBLISHED_UNTIL > TODAY else TODAY + timedelta(days=60)
    names = names if names is not None else topo_names(json_dir)
    raw = json.load(open(raw_path / raw_name, encoding="utf-8"))
    known = {t["tx"]: t for trains in raw.values() for t in trains}

    # 邊抓邊存：中斷後重跑（三天內）直接沿用抓過的頁，完成後刪除
    partial = raw_path / f"{out_name}.partial.jsonl"
    cache, clock = {}, threading.Lock()
    if partial.exists() and time.time() - partial.stat().st_mtime > 3 * 86400:
        partial.unlink()
    if partial.exists():
        for line in open(partial, encoding="utf-8"):
            try:
                qs, path, got = json.loads(line)
            except ValueError:                     # 中斷時寫到一半的最後一行
                continue
            cache[(qs, path)] = got
        print(f"↩️ 接續上次進度：已有 {len(cache)} 頁", flush=True)
    log = open(partial, "a", encoding="utf-8")
    log.write("\n")

    def links(job):
        if tuple(job) in cache:
            return cache[tuple(job)]
        html = get(f"{BASE}{job[1]}?{job[0]}")
        if html is None:
            return None
        got = re.findall(r'(/timetable/railway/train\?[^"\']+)', html)
        with clock:
            log.write(json.dumps([*job, got]) + "\n")
            log.flush()
        return got

    def tx_of(u):
        return re.search(r"tx=([^&]+)", u).group(1)

    # 選站：反覆挑「經過最多未涵蓋列車」的站，並以實際抓到的方向頁確認涵蓋
    # （同一站的另一方向可能掛在別條路線，只看站名會漏，如 和倉温泉）
    left = {tx: {clean_station_name(s[0]) for s in t["stops"][:-1]} & names for tx, t in known.items()}
    station_pages = defaultdict(set)
    for lid in LINES:
        for name, path in named_direction_links(lid, names):
            station_pages[name].add(path)
    seen, used = {}, set()             # seen: 方向頁 → 代表日的 tx 集合
    while True:
        n = Counter(s for v in left.values() for s in v - used if station_pages[s])
        if not n:
            break
        hub = max(sorted(n), key=n.get)
        used.add(hub)
        todo = [(f"dw={dw}", p) for p in sorted(station_pages[hub] - set(seen)) for dw in DAYS.values()]
        with ThreadPoolExecutor(workers) as ex:
            for (_, p), got in zip(todo, ex.map(links, todo)):
                if got is None:
                    print(f"❌ 方向頁抓取失敗 {p}，不寫檔")
                    sys.exit(1)
                seen.setdefault(p, set()).update(map(tx_of, got))
        found = set().union(*seen.values())
        left = {tx: v for tx, v in left.items() if tx not in found}
    if left:
        print(f"  ⚠️ {len(left)} 班不在任何方向頁上：{sorted(left)[:5]}")
    # 內容完全相同的頁（許多站的 d1／d2 都列兩個方向）與沒有列車的頁只留一個
    pages = sorted({frozenset(v): p for p, v in sorted(seen.items(), reverse=True) if v}.values())
    dates = [TODAY + timedelta(days=i) for i in range((until - TODAY).days + 1)]
    print(f"📅 逐日掃描 {dates[0]} – {dates[-1]}：{len(dates)} 天 × {len(pages)} 頁（{len(used)} 站）", flush=True)

    run, url, jobs = defaultdict(set), {}, [(f"dt={d:%Y%m%d}", p) for d in dates for p in pages]
    for attempt in range(3):
        FAILS.clear()
        failed = []
        with ThreadPoolExecutor(workers) as ex:
            for i, (job, got) in enumerate(zip(jobs, ex.map(links, jobs)), 1):
                if got is None:
                    failed.append(job)
                for u in got or []:
                    tx = tx_of(u)
                    run[tx].add(job[0])
                    url.setdefault(tx, u.replace("&amp;", "&"))
                if i % 500 == 0:
                    print(f"  逐日頁 {i}/{len(jobs)}｜列車 {len(run)}（新 {len(set(run) - set(known))}）", flush=True)
        jobs = failed
        if not jobs:
            break
    # 少一頁就會把那天的車誤判成停駛
    if jobs or not run:
        print(f"❌ {len(jobs)} 頁抓取失敗（{jobs[:3]}），不寫檔")
        sys.exit(1)

    extra = []
    new = sorted(set(run) - set(known))
    with ThreadPoolExecutor(workers) as ex:
        for tx, html in zip(new, ex.map(lambda tx: get(BASE + url[tx]), new)):
            t = parse_train(html) if html else {"stops": []}
            if len(t["stops"]) < 2:
                print(f"❌ 列車頁無法解析 {url[tx]}，不寫檔")
                sys.exit(1)
            extra.append({**t, "no": tx.split("-")[-1], "tx": tx})
    with open(raw_path / out_name, "w", encoding="utf-8") as f:
        json.dump({"dates": [d.isoformat() for d in dates],
                   "run": {tx: "".join("1" if f"dt={d:%Y%m%d}" in ds else "0" for d in dates) for tx, ds in sorted(run.items())},
                   "extra": extra}, f, ensure_ascii=False)
    log.close()
    partial.unlink()
    print(f"✅ 逐日掃描：{len(run)} 班，其中補抓 {len(extra)} 班；"
          f"原有 {len(set(known) - set(run))} 班在期間內沒有出現")


def dated_days(raw, dated):
    """raw＋逐日掃描結果 → {"weekday": [...], "holiday": [...]}，每班帶 op=(kind, dates) 與 key。

    前端平日讀 weekday 檔、週末與國定假日讀 holiday 檔，所以依日期種類分兩份：
    全開 → daily；開超過一半 → except（停駛日）；其餘 → irregular（行駛日）。
    """
    holidays = set(json.load(open(HOLIDAYS_JSON, encoding="utf-8")))
    dates = dated["dates"]
    is_hol = {d: date.fromisoformat(d).weekday() >= 5 or d in holidays for d in dates}
    trains = {t["tx"]: t for ts in (*raw.values(), dated["extra"]) for t in ts}
    # 同番號、同起站時刻＝同一班車：跨線重複列出的合併行駛日；停靠站不同的取較完整的一筆，
    # 只有日期不重疊時（某些日子改變停靠站）才兩筆都留
    groups = defaultdict(list)
    for tx, bits in dated["run"].items():
        t = trains[tx]
        groups[(t["no"], str(t["stops"][0][0]), str(t["stops"][0][2]))].append(
            (t, {d for d, b in zip(dates, bits) if b == "1"}))
    out = {"weekday": [], "holiday": []}
    for members in groups.values():
        merged = []
        for t, run in sorted(members, key=lambda m: (-len(m[0]["stops"]), m[0]["tx"])):
            same = next((m for m in merged if m[0]["stops"] == t["stops"]), None)
            if same:
                same[1].update(run)
                if t.get("labels"):
                    same[0]["labels"] = {**same[0].get("labels", {}), **t["labels"]}
            else:
                merged.append((dict(t), set(run)))
        taken = set()
        for t, run in merged:
            run -= taken
            taken |= run
            for day in out:
                days = [d for d in dates if is_hol[d] == (day == "holiday")]
                on, off = [d for d in days if d in run], [d for d in days if d not in run]
                if on:
                    out[day].append({**t, "key": t["tx"], "op": _op(on, days), "run_dates": sorted(run),
                                     "on": on, "pool": days})
    return out


def _op(on, pool):
    off = [d for d in pool if d not in set(on)]
    return ("daily", []) if not off else ("except", off) if len(off) < len(on) else ("irregular", list(on))


MIN_SHARED = 3           # 連續幾個站間時刻相同才算同一列車（複線並走偶爾會同分）


def link_trains(trains, sub_types=()):
    """途中變更番号／種別的車切段接成直通；併結的兩班只留主車全程，另一班留獨走段。

    切點取自各站方向頁實際列出的番号與種別（labels）。sub_types：併結時當作附屬的種別標籤。
    回傳給 convert() 的列車（ready＝處理好的停靠、links＝對方 key 與動作）。
    """
    rep, out = Counter(), []
    for group in same_timeline(sorted(trains, key=lambda t: t["tx"])):
        # 某些日子才換號的車：依「當天有哪幾個番号」把行駛日分開處理
        sets = defaultdict(list)
        for d in sorted({d for t in group for d in t.get("on", ())}):
            sets[tuple(i for i, t in enumerate(group) if d in t["on"])].append(d)
        variants = [[{**group[i], "on": ds, "op": _op(ds, group[i]["pool"])} for i in ids]
                    for ids, ds in sets.items()] or [group]
        for nv, g in enumerate(variants):
            stops = to_stops(g[0]["stops"])
            if len(stops) < 2:
                continue
            marks = []
            for x in stops[:-1]:
                k = str(x["dep"] % 1440)
                hit = [(t["no"], label_of({**t, "type": t["labels"][k]})) for t in g if k in t.get("labels", {})]
                marks.append(hit[0] if hit else None)
            cuts, cur = [], None
            for i, m in enumerate(marks):
                if m and m != cur:
                    cuts.append((m, i if cuts else 0))
                    cur = m
            if len({t["no"] for t in g}) > max(1, len({m[0] for m, _ in cuts})):
                rep["有番号沒列在任何站（用單一番号）"] += 1
            cuts = cuts or [((g[0]["no"], label_of(g[0])), 0)]
            prev = None
            for ((no, typ), a), z in zip(cuts, [c[1] for c in cuts[1:]] + [len(stops) - 1]):
                t = {**g[0], "no": no, "label": typ, "key": f"{g[0]['tx']}#{nv}.{a}", "links": [],
                     "ready": [dict(x) for x in stops[a:z + 1]]}
                if prev:
                    prev["links"].append((t["key"], stops[a]["sta"], "direct"))
                    rep["途中變更番号/種別"] += 1
                prev = t
                out.append(t)

    # 併結：連續多站時刻相同、只有一端分開的兩班
    def shared_runs():
        idx, pairs = defaultdict(list), defaultdict(list)
        for t in out:
            for i, (a, b) in enumerate(zip(t["ready"], t["ready"][1:])):
                idx[(a["sta"], a["dep"], b["sta"], b["arr"])].append((t, i))
        for v in idx.values():
            for k, (a, i) in enumerate(v):
                for b, j in v[k + 1:]:
                    pairs[(a["key"], b["key"])].append((i, j, a, b))
        for v in pairs.values():
            v.sort(key=lambda x: x[0])
            i, j, a, b = v[0]
            na, nb = v[-1][0] - i + 1, v[-1][1] - j + 1
            if len(v) >= MIN_SHARED and len(v) >= 0.8 * max(na, nb):   # 兩筆資料偶爾差一站，容許小缺口
                yield a, b, i, j, na, nb

    for a, b, i, j, na, nb in sorted(shared_runs(), key=lambda x: (-x[4], x[0]["key"], x[1]["key"])):
        # 共用區間沒列在方向頁上的一方是附屬；其次看 sub_types；再來是停靠站少的
        def weight(t, k, n):
            lab = t.get("labels")
            own = [str(x["dep"] % 1440) for x in t["ready"][k:k + n]]
            return (not lab or any(d in lab for d in own), t["label"] not in sub_types, len(t["ready"]))
        main, sub, k, n = (a, b, j, nb) if weight(a, i, na) >= weight(b, j, nb) else (b, a, i, na)
        if sub.get("trimmed") or main.get("trimmed"):
            continue
        both = [d for d in sub.get("on", ()) if d in set(main.get("on", ()))]
        if "on" in sub and not both:
            continue
        head, tail = k == 0, k + n == len(sub["ready"]) - 1
        if head == tail:
            rep[f"併結全程（不裁切）：{main['label']}＋{sub['label']}"] += 1
            continue
        rest = [d for d in sub.get("on", ()) if d not in set(both)]
        if rest:                                   # 主車沒開的日子，附屬車自己跑全程
            out.append({**sub, "key": sub["key"] + "+", "links": list(sub["links"]), "on": rest,
                        "op": _op(rest, sub["pool"]), "ready": [dict(x) for x in sub["ready"]]})
            sub["on"], sub["op"] = both, _op(both, sub["pool"])
        if head:
            sta, sub["ready"], act = sub["ready"][n]["sta"], sub["ready"][n:], "split"
        else:
            sta, sub["ready"], act = sub["ready"][k]["sta"], sub["ready"][:k + 1], "merge"
            sub["links"] = []
        sub["trimmed"] = True
        main["links"].append((sub["key"], sta, act))
        sub["links"].append((main["key"], sta, act))
        rep[f"併結：{main['label']}＋{sub['label']}"] += 1
    for k, n in rep.most_common():
        print(f"  🔗 {k}：{n}")
    return out


def runs_on(item, d):
    """與前端 dayFilter 相同的判斷。"""
    if item.get("operation") == "irregular":
        return d in item["dates"]
    return d not in item.get("exclude_dates", [])


def scrape(json_dir, LINES, argv=None, names=None, out_name="raw_timetable.json", dates_name=None):
    """駅探 → raw/out_name。LINES = {lineId: 說明}；只掃 names（預設＝拓樸內站名）的站。

    dates_name 有給時接著逐日掃描（scan_dates）存成該檔；--dates-only 只重做逐日掃描。
    """
    JSON_DIR, RAW_DIR = Path(json_dir), raw_dir(json_dir)
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--lines", default="")
    ap.add_argument("--dates-only", action="store_true")
    args = ap.parse_args(argv)
    lines = args.lines.split(",") if args.lines else list(LINES)
    names = names if names is not None else topo_names(JSON_DIR)
    if args.dates_only:
        return scan_dates(JSON_DIR, LINES, names, args.workers, raw_name=out_name, out_name=dates_name)

    pages = PageCache(RAW_DIR / f"{out_name}.partial.jsonl")
    ls = []
    for lid in lines:
        d = direction_links(lid, names)
        print(f"  {lid} {LINES.get(lid, '')}: {len(d)} 方向頁")
        ls.extend(d)
    ls = sorted(set(ls))

    # 收集列車連結：以 (dw, tx) 去重
    trains = {k: {} for k in DAYS}
    labels = {k: defaultdict(dict) for k in DAYS}      # day → tx → {發車分鐘: 種別}
    jobs = [(day, dw, p) for day, dw in DAYS.items() for p in ls]
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(pages.fetch, f"{p}?dw={dw}", lambda p=p, dw=dw: train_labels(p, dw)): day for day, dw, p in jobs}
        for i, f in enumerate(as_completed(futs), 1):
            day = futs[f]
            for u, dep, label in f.result():
                tx = re.search(r"tx=([^&]+)", u)
                if tx:
                    trains[day].setdefault(tx.group(1), u)
                    if dep is not None and label:
                        labels[day][tx.group(1)][dep] = label
            if i % 200 == 0:
                print(f"  方向頁 {i}/{len(jobs)}", flush=True)
    print(f"🚆 平日 {len(trains['weekday'])} / 休日 {len(trains['holiday'])} 班")

    out = {k: [] for k in DAYS}
    tjobs = [(day, tx, u) for day in DAYS for tx, u in trains[day].items()]

    def work(day, tx, u):
        def load():
            html = get(BASE + u)
            return parse_train(html) if html else None
        t = pages.fetch(f"{day}|{tx}", load)
        if not t:
            return day, None
        t = dict(t)
        t["no"] = tx.split("-")[-1]
        t["tx"] = tx
        t["labels"] = {str(k): v for k, v in sorted(labels[day][tx].items())}
        return day, t

    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(work, *j) for j in tjobs]
        for i, f in enumerate(as_completed(futs), 1):
            day, t = f.result()
            if t and len(t["stops"]) >= 2:
                out[day].append(t)
            if i % 500 == 0:
                print(f"  列車頁 {i}/{len(tjobs)}｜失敗 {len(FAILS)}", flush=True)

    if FAILS:
        print(f"  重試失敗的 {len(FAILS)} 頁：{FAILS[:5]}")
        got = {(day, t["tx"]) for day in DAYS for t in out[day]}
        FAILS.clear()
        for j in tjobs:
            if (j[0], j[1]) not in got:
                day, t = work(*j)
                if t and len(t["stops"]) >= 2:
                    out[day].append(t)

    for trains_ in out.values():
        prune_labels(trains_, names)

    total = sum(len(v) for v in out.values())
    print(f"✅ 取得 平日 {len(out['weekday'])} / 休日 {len(out['holiday'])}｜失敗 {len(FAILS)}")
    if total == 0:
        print("❌ 0 班，不寫檔")
        sys.exit(1)
    if len(FAILS) > 0.03 * max(1, len(tjobs)):
        print("⚠️ 失敗率 >3%，請檢查", FAILS[:5])
    with open(RAW_DIR / out_name, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    pages.done()
    print(f"📄 {RAW_DIR / out_name}")
    if dates_name:
        scan_dates(JSON_DIR, LINES, names, args.workers, raw_name=out_name, out_name=dates_name)



# ============================================================ 轉換
TODAY = date.today()


HORIZON = 200    # 「〜までの土曜・休日」等條件式展開到今天起幾天


def _ymd(mon, d):
    """月份推年：比今天早兩個月以上的月份視為明年（11 月爬到「2月」→ 隔年）。"""
    year = TODAY.year if mon >= TODAY.month - 2 else TODAY.year + 1
    try:
        return date(year, mon, d)
    except ValueError:
        return None


def _explicit(text):
    """「11月2・20〜22日・12月29日〜1月2・8〜10日」→ date 集合（〜 可跨月）。"""
    out, mon, prev = set(), None, None
    tok = re.finditer(r"(\d{1,2})月|(\d{1,2})日?\s*[~～〜]\s*(?:(\d{1,2})月)?(\d{1,2})|(\d{1,2})", text)
    for m in tok:
        if m.group(1):
            mon = int(m.group(1))
        elif m.group(2) and mon:
            d0 = _ymd(mon, int(m.group(2)))
            if m.group(3):
                mon = int(m.group(3))
            d1 = _ymd(mon, int(m.group(4)))
            if d0 and d1 and d1 < d0:          # 跨年（12月29日〜1月2日）
                d1 = date(d0.year + (d1.month < d0.month), d1.month, d1.day)
            while d0 and d1 and d0 <= d1:
                out.add(d0)
                d0 += timedelta(days=1)
        elif m.group(5) and mon:
            x = _ymd(mon, int(m.group(5)))
            if x:
                out.add(x)
    return out


def _weekday_set(spec):
    """「金・土曜」「土曜・休日」「平日」→ Python weekday 集合（休日僅以週日近似，不含國定假日）。"""
    s = set()
    for ch, wd in (("月", 0), ("火", 1), ("水", 2), ("木", 3), ("金", 4), ("土", 5)):
        if ch in spec:
            s.add(wd)
    if "休日" in spec or "日曜" in spec:
        s.add(6)
    if "平日" in spec:
        s |= {0, 1, 2, 3, 4}
    return s


def _clause_dates(cl):
    days = [TODAY + timedelta(days=i) for i in range(HORIZON)]
    # 「X月Y日までの土曜・休日」
    m = re.match(r"(\d{1,2})月(\d{1,2})日までの(.+)$", cl)
    if m:
        end, wds = _ymd(int(m.group(1)), int(m.group(2))), _weekday_set(m.group(3))
        return {d for d in days if end and d <= end and d.weekday() in wds}
    # 「…の毎日」/「2月6〜28日の土曜・休日」
    m = re.match(r"(.+?)の(毎日|.*(?:曜|休日|平日).*)$", cl)
    if m:
        ds = _explicit(m.group(1))
        if m.group(2) != "毎日":
            wds = _weekday_set(m.group(2))
            ds = {d for d in ds if d.weekday() in wds}
        return ds
    return _explicit(cl)


def parse_dates(text):
    t = unicodedata.normalize("NFKC", text)
    t = re.sub(r"(運転|運休)$", "", t)
    out = set()
    for cl in t.split("と"):
        out |= _clause_dates(cl.strip())
    return sorted(d.isoformat() for d in out)


def classify_operation(opday):
    """→ (kind, dates)。kind: daily / weekday / weekend / irregular（特定日運轉）/ except（特定日運休）。"""
    t = unicodedata.normalize("NFKC", opday or "").strip()
    if not t:
        return "daily", []
    if re.fullmatch(r"(土曜・?休日|土休日)運転", t):
        return "weekend", []
    if t == "平日運転":
        return "weekday", []
    if t.endswith("運休"):
        return "except", parse_dates(t)
    return "irregular", parse_dates(t)


def to_stops(raw_stops, day_start=0):
    """[[name, arr, dep]] → [{sta, arr, dep}]，補缺時刻並處理跨夜（+1440）。

    day_start：始發時刻早於這一分鐘的車算前一天的深夜（終電後的車，如 180＝3:00）。
    有真的在凌晨始發的車（JR 夜行臨時列車）的系統不要設。
    """
    first = next((d if d is not None else a for _, a, d in raw_stops if a is not None or d is not None), day_start)
    out, prev, off = [], None, 1440 if first < day_start else 0
    for name, arr, dep in raw_stops:
        arr = dep if arr is None else arr
        dep = arr if dep is None else dep
        if arr is None:
            continue
        a, d = arr + off, dep + off
        if prev is not None and a < prev - 600:
            off += 1440
            a += 1440
            d += 1440
        if d < a - 600:
            d += 1440
        prev = d
        out.append({"sta": clean_station_name(name), "arr": a, "dep": d})
    return out


def build_segment_index(topo):
    name2segs = defaultdict(set)
    seg_order = {}
    for seg in topo["segments"]:
        idx = {}
        for i, st in enumerate(seg["stations"]):
            name2segs[st["name"]].add(seg["id"])
            idx[st["name"]] = i
        seg_order[seg["id"]] = idx
    return name2segs, seg_order


def assign_segments(stops, name2segs, seg_order):
    cand = [name2segs.get(s["sta"], set()) for s in stops]
    runs, i, n = [], 0, len(stops)
    while i < n - 1:
        common = cand[i] & cand[i + 1]
        if not common:
            i += 1
            continue

        def reach(seg):
            j = i + 1
            while j + 1 < n and seg in cand[j + 1]:
                j += 1
            return j

        best = max(sorted(common),
                   key=lambda s: (reach(s),
                                  -abs(seg_order[s][stops[i]["sta"]]
                                       - seg_order[s][stops[i + 1]["sta"]])))
        j = reach(best)
        runs.append((best, stops[i:j + 1]))
        i = j
    return runs


def other_segments(stops, name2id):
    """連續落在拓樸外的停靠 → is_other 段；頭尾境界站用本系統拓樸 id。"""
    out, n, i = [], len(stops), 0
    while i < n:
        if stops[i]["sta"] in name2id:
            i += 1
            continue
        j = i
        while j + 1 < n and stops[j + 1]["sta"] not in name2id:
            j += 1
        lo = i - 1 if i > 0 else i
        hi = j + 1 if j + 1 < n else j
        block = stops[lo:hi + 1]
        ops = Counter(CFG["station_to_operator"].get(s["sta"], "") for s in block
                      if s["sta"] not in name2id)
        ops.pop("", None)
        op = ops.most_common(1)[0][0] if ops else "他社線"
        s_list, t_list, v_list = [], [], []
        for k, x in enumerate(block):
            s_list.append(x.get("_sid") or name2id.get(x["sta"]) or x["sta"])
            t_list.extend([x["arr"], x["dep"]])
            v_list.append(2 if x.get("pass") else 0 if k == 0 else (3 if k == len(block) - 1 else 1))
        seg = {"id": f"other_{op}", "s": s_list, "t": t_list, "v": v_list,
               "is_other": True, "system_name": op}
        if op in CFG["other_paths"]:
            seg["system_path"] = CFG["other_paths"][op]
        out.append(seg)
        i = j + 1
    return out


def uniquify(out):
    """列車番号撞號（不同區域同號）→ `號碼|首站id`，前端只顯示 | 之前。"""
    groups = defaultdict(list)
    for it in out:
        groups[it["no"]].append(it)
    n = 0
    for no, items in groups.items():
        if len(items) == 1:
            continue
        n += 1
        seen = Counter()
        for it in items:
            own = [s for s in it["segments"] if not s.get("is_other")] or it["segments"]   # 只剩他社區間的車
            first = min(own, key=lambda s: s["t"][0])
            k = f"{no}|{first['s'][0]}"
            seen[k] += 1
            it["no"] = k if seen[k] == 1 else f"{k}_{int(first['t'][0])}"
    return n


def label_of(t):
    if CFG.get("label_fn"):
        return CFG["label_fn"](t)
    typ = (t["type"] or "普通").strip()
    if typ in CFG["generic_types"]:
        return typ
    if typ.startswith("ホームライナー"):
        return "ホームライナー"
    if "ライナー" in typ:              # あいの風ライナー・IRいしかわライナー 等（非特急）
        return typ
    if typ == "みえ":
        return "快速みえ"
    if typ.startswith(("快速", "寝台特急", "急行")):
        return typ
    return typ if typ.startswith("特急") else f"特急{typ}"


def convert(raw, topo, name2id, seg_name2id, name2segs, seg_order, ip, report):
    seen, out = set(), []
    for t in raw:
        if t["type"] in CFG["skip_types"]:
            continue
        stops = t["ready"] if "ready" in t else to_stops(t["stops"])
        if len(stops) < 2:
            continue
        key = t.get("key") or (t["no"], stops[0]["sta"], stops[0]["dep"])
        if key in seen:
            continue
        seen.add(key)

        runs = assign_segments(stops, name2segs, seg_order)
        # 沒有共同路段、但相鄰兩站都在自家拓樸內（長野→上田 直達，中途換路段）→ 留著，由內插找路
        if not runs and not any(x["sta"] in name2id and y["sta"] in name2id for x, y in zip(stops, stops[1:])):
            report["no_segment"] += 1
            continue
        segments = []
        for seg_id, sub in runs:
            s_list = [seg_name2id[seg_id][x["sta"]] for x in sub]
            for x, sid in zip(sub, s_list):
                x["_sid"] = sid
            t_list = [v for x in sub for v in (x["arr"], x["dep"])]
            v_list = [2 if x.get("pass") else 0 if k == 0 else (3 if k == len(sub) - 1 else 1) for k, x in enumerate(sub)]
            segments.append({"id": seg_id, "s": s_list, "t": t_list, "v": v_list})
        covered = {id(x) for _, sub in runs for x in sub}
        for x in stops:
            if id(x) not in covered and x["sta"] in name2id:
                sg = sorted(name2segs[x["sta"]])[0]
                segments.append({"id": sg, "s": [seg_name2id[sg][x["sta"]]],
                                 "t": [x["arr"], x["dep"]], "v": [1]})
        segments.extend(other_segments(stops, name2id))
        for x in stops:
            if x["sta"] not in name2id:
                report["drop:" + x["sta"]] += 1
        item = {"no": t["no"], "type": t.get("label") or label_of(t), "segments": segments}
        if t.get("links"):
            item["_links"] = t["links"]
        if "ready" in t:
            item["_key"] = key
        # 逐日掃描的系統（新幹線）直接給 (kind, dates)，其餘由「運転日」文字推得
        op, dates = t.get("op") or classify_operation(t.get("opday"))
        if op == "irregular" and dates:
            item["operation"], item["dates"] = "irregular", dates
            report["irregular"] += 1
        elif op == "except" and dates:
            item["exclude_dates"] = dates
            report["except"] += 1
        elif op in ("irregular", "except"):
            report["irregular_nodate:" + t["opday"]] += 1
        ip.process_train(item)
        out.append(item)
    report["dup_collisions"] += uniquify(out)
    return out


def drop_partial(groups):
    """同番号、同起訖時刻但停靠站較少的重複列車 → 只留停靠站最多的一筆。

    京阪ライナー 有兩個 tx：一筆列全部停靠站，另一筆省略只供上車的站。
    """
    best = {}
    for g in groups:
        s = g[0]["stops"]
        k = (g[0]["no"], str(s[0]), str(s[-1]))
        if k not in best or len(s) > len(best[k][0]["stops"]):
            best[k] = g
    return best.values()


def _pieces(group, stops):
    """同一時刻表的一組 tx → [(番号, 種別, 起站索引, 訖站索引)]；途中變更種別就切成多段。"""
    marks = []                                   # 每個發車站適用的 (番号, 種別)
    for s in stops[:-1]:
        hit = [(t["no"], t["labels"][str(s["dep"] % 1440)]) for t in group
               if str(s["dep"] % 1440) in t.get("labels", {})]
        marks.append(hit[0] if hit else None)    # 他社線的站沒掃到 → None
    known = [m for m in marks if m]
    if len({typ for _, typ in known}) < 2:
        # 沒有途中變更：種別以掃到的標示為準，沒有標示才用列車頁的
        t = group[0]
        return [(known[0][0] if known else t["no"], known[0][1] if known else t["type"], 0, len(stops) - 1)]
    out, start, cur = [], 0, known[0]
    for i, m in enumerate(marks):
        if m and m[1] != cur[1]:
            out.append((*cur, start, i))
            start, cur = i, m
    return out + [(*cur, start, len(stops) - 1)]


def load_days(json_dir):
    """raw_timetable.json → {"weekday": [...], "holiday": [...]}，給自備轉換邏輯的系統用。

    每班 {code, type, dest, opday, stops:[{name, arr, dep}]}：已補缺時刻、處理跨夜；站名換回
    拓樸的寫法（駅探「星ケ丘」→ 拓樸「星ヶ丘」）；同檔撞號的 code 加上「|始發站」。
    時刻完全相同的重複列車合併；途中變更種別的車切成多段，前後段以 direct_to/direct_at 互指。
    """
    topo = json.load(open(Path(json_dir) / "topology.json", encoding="utf-8"))
    raw = json.load(open(raw_dir(json_dir) / "raw_timetable.json", encoding="utf-8"))
    own = {clean_station_name(st["name"]): st["name"] for seg in topo["segments"] for st in seg["stations"]}
    days = {}
    for day, trains in raw.items():
        out, used, kept, split = [], set(), 0, 0
        for group in drop_partial(same_timeline(sorted(trains, key=lambda t: t["tx"]))):
            stops = [{"name": own.get(s["sta"], s["sta"]), "arr": s["arr"], "dep": s["dep"]}
                     for s in to_stops(group[0]["stops"])]
            if len(stops) < 2:
                continue
            kept += 1
            pieces = []
            for no, typ, a, z in _pieces(group, stops):
                code = no
                if code in used:
                    code = f"{no}|{stops[a]['name']}"
                if code in used:
                    code = f"{code}_{stops[a]['dep']}"
                used.add(code)
                pieces.append({"code": code, "type": typ, "dest": group[0]["dest"],
                               "opday": group[0]["opday"], "stops": [dict(s) for s in stops[a:z + 1]]})
            for x, y in zip(pieces, pieces[1:]):
                join = y["stops"][0]["name"]
                x["direct_to"], x["direct_at"] = y["code"], join
                y["direct_to"], y["direct_at"] = x["code"], join
            split += len(pieces) > 1
            out.extend(pieces)
        days[day] = out
        print(f"  {day}: {len(trains)} 筆 → {len(out)} 班（合併重複 {len(trains) - kept}、途中變更種別 {split}）")
    return days


def convert_system(json_dir, link=False, sub_types=()):
    """raw_timetable.json → timetable_weekday/holiday.json（先呼叫 configure()）。

    link=True：處理途中變更番号與併結（link_trains），寫成 coupled_with。
    """
    JSON_DIR = Path(json_dir)
    OUT_DIR = JSON_DIR / "timetable"
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    raw = json.load(open(raw_dir(JSON_DIR) / "raw_timetable.json", encoding="utf-8"))
    dates_file = raw_dir(JSON_DIR) / "raw_dates.json"
    dated = json.load(open(dates_file, encoding="utf-8")) if dates_file.exists() else None
    if dated:
        raw = dated_days(raw, dated)
    raw = {day: [t for t in ts if not t["tx"].startswith(CFG["skip_tx"])] for day, ts in raw.items()}
    if link:
        raw = {day: link_trains([t for t in ts if t["type"] not in CFG["skip_types"]], sub_types)
               for day, ts in raw.items()}
    seg_name2id = {seg["id"]: {st["name"]: st["id"] for st in seg["stations"]}
                   for seg in topo["segments"]}
    name2id = {}
    for seg in topo["segments"]:
        for st in seg["stations"]:
            name2id.setdefault(st["name"], st["id"])
    name2segs, seg_order = build_segment_index(topo)
    ip = PassInterpolator(topo)
    report = Counter()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fname = {"weekday": "timetable_weekday.json", "holiday": "timetable_holiday.json"}
    outs = {day: convert(trains, topo, name2id, seg_name2id, name2segs, seg_order, ip, report)
            for day, trains in raw.items()}
    # 特定日運轉的車兩檔都放：國定假日在週間（11/3、11/23）時前端讀休日檔，但週六臨時車
    # 只會出現在休日清單、平日臨時車只在平日清單 → 兩邊互補，由 dates 決定哪天顯示。
    def key(it):
        own = [s for s in it["segments"] if not s.get("is_other")]
        return (it["no"].split("|")[0], own[0]["s"][0], own[0]["t"][1])
    for a, b in () if dated else (("weekday", "holiday"), ("holiday", "weekday")):
        have = {key(i) for i in outs[b]}
        extra = [i for i in outs[a] if i.get("operation") == "irregular" and key(i) not in have]
        outs[b].extend(extra)
        report["copied_" + b] += len(extra)
    for day, out in outs.items():
        uniquify(out)
        no_of = {it.pop("_key"): it["no"] for it in out if "_key" in it}
        for it in out:
            links = [{"train_id": no_of[k], "station_id": name2id[sta], "action": act}
                     for k, sta, act in it.pop("_links", ()) if k in no_of and sta in name2id]
            if links:
                it["coupled_with"] = links
        with open(OUT_DIR / fname[day], "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        print(f"📄 {fname[day]}: {len(out)} 班（raw {len(raw[day])}，含另一檔補入的特定日車 "
              f"{report['copied_' + day]}）｜種別 {dict(Counter(i['type'] for i in out).most_common())}")

    print(f"🧭 內插通過站 {ip.stats['pass_added']}（跨段找路 {ip.stats['cross_seg']} 種）")
    if ip.implausible:
        print(f"   ⚠️ 隱含速度過高放棄：{[f'{a}→{b}' for a, b in ip.implausible][:30]}")
    if ip.unreachable:
        print(f"   ⚠️ 無路可通：{list(ip.unreachable)[:30]}")
    print(f"📅 特定日運轉 {report['irregular']} 班、特定日運休 {report['except']} 班；無法解析日期："
          f"{[k[17:] for k in report if k.startswith('irregular_nodate:')][:10]}")
    print(f"🔢 撞號列車番号 {report['dup_collisions']}｜無本系統段 {report['no_segment']} 班")
    drops = Counter({k[5:]: v for k, v in report.items() if k.startswith("drop:")})
    unknown = [(n, c) for n, c in drops.most_common() if n not in CFG["station_to_operator"]]
    print(f"⚠️ 拓樸外站 {len(drops)} 種；未歸屬 operator 的前 40：{unknown[:40]}")


