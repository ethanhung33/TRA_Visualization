#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 東海旅客鉄道 (JR Central) 在來線時刻表爬蟲（駅探 ekitan.com）

為什麼不用 navitime：JR 東海沒有像 JR 東日本那樣的官方逐車時刻表站；navitime 的 stops 頁
沒有列車番号。駅探的列車頁 URL 參數 tx 尾端就是真正的列車番号（如 3121F、1002M），
且平日/休日可用 ?dw=0 / ?dw=2 明確指定。

端點鏈：
  路線頁   /timetable/railway/line/{lineId}            → 各站各方向 line-station 連結（文件順序：站名 a 後接方向 a）
  方向頁   /timetable/railway/line-station/{x-y}/dN?dw={0|2} → 該站該方向所有班次的 /train? 連結
  列車頁   /timetable/railway/train?...&tx=...-{列車番号}&dw=...  → 表頭（路線・始発／種別　行先）＋各站 着/発

輸出：json/raw_timetable.json  {"weekday":[train...], "holiday":[train...]}
  train = {no, type, dest, line, stops:[[站名, 着|None, 発|None], ...]}

用法：
    py data/Japan/JR_Central/script/timetable.py [--workers 4] [--lines 5002,3102]
"""
import re
import sys
import json
import time
import argparse
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).parent))
from station_name import clean_station_name   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
BASE = "https://ekitan.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
INTERVAL = 0.25          # 全線程共用的請求最小間隔（秒）

# 駅探 lineId → 說明。只掃拓樸內的站（境界外的 関西本線 亀山以西、高山本線 猪谷以北等跳過）
LINES = {
    "5002": "東海道本線 熱海〜米原", "5004": "東海道本線 大垣〜美濃赤坂",
    "3102": "中央本線 塩尻〜名古屋", "6101": "関西本線 名古屋〜亀山",
    "6400": "紀勢本線", "7400": "高山本線", "7700": "飯田線", "7800": "身延線",
    "32500": "御殿場線", "7300": "太多線", "7500": "武豊線", "36300": "名松線",
    "36400": "参宮線",
}
DAYS = {"weekday": "0", "holiday": "2"}

SESSION = requests.Session()
SESSION.headers.update(HEADERS)
_lock = threading.Lock()
_next = [0.0]
FAILS = []


def get(url):
    for attempt in range(4):
        with _lock:
            now = time.monotonic()
            slot = max(now, _next[0])
            _next[0] = slot + INTERVAL
        if slot > now:
            time.sleep(slot - now)
        try:
            r = SESSION.get(url, timeout=30)
            if r.status_code == 200:
                return r.text
            if r.status_code in (403, 429, 503):
                time.sleep(30 * (attempt + 1))
                continue
            break
        except Exception:
            time.sleep(3)
    FAILS.append(url)
    return None


def topo_names():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    return {st["name"] for seg in topo["segments"] for st in seg["stations"]}


def direction_links(line_id, names):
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
            out.append(h.split("?")[0])
    return out


def train_links(ls_path, dw):
    html = get(f"{BASE}{ls_path}?dw={dw}")
    if not html:
        return []
    return set(re.findall(r'(/timetable/railway/train\?[^"\']+)', html))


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--lines", default="")
    args = ap.parse_args()
    lines = args.lines.split(",") if args.lines else list(LINES)
    names = topo_names()

    ls = []
    for lid in lines:
        d = direction_links(lid, names)
        print(f"  {lid} {LINES.get(lid, '')}: {len(d)} 方向頁")
        ls.extend(d)
    ls = sorted(set(ls))

    # 收集列車連結：以 (dw, tx) 去重
    trains = {k: {} for k in DAYS}
    jobs = [(day, dw, p) for day, dw in DAYS.items() for p in ls]
    with ThreadPoolExecutor(args.workers) as ex:
        futs = {ex.submit(train_links, p, dw): day for day, dw, p in jobs}
        for i, f in enumerate(as_completed(futs), 1):
            day = futs[f]
            for u in f.result():
                u = u.replace("&amp;", "&")
                tx = re.search(r"tx=([^&]+)", u)
                if tx:
                    trains[day].setdefault(tx.group(1), u)
            if i % 200 == 0:
                print(f"  方向頁 {i}/{len(jobs)}", flush=True)
    print(f"🚆 平日 {len(trains['weekday'])} / 休日 {len(trains['holiday'])} 班")

    out = {k: [] for k in DAYS}
    tjobs = [(day, tx, u) for day in DAYS for tx, u in trains[day].items()]

    def work(day, tx, u):
        html = get(BASE + u)
        if not html:
            return day, None
        t = parse_train(html)
        t["no"] = tx.split("-")[-1]
        t["tx"] = tx
        return day, t

    with ThreadPoolExecutor(args.workers) as ex:
        futs = [ex.submit(work, *j) for j in tjobs]
        for i, f in enumerate(as_completed(futs), 1):
            day, t = f.result()
            if t and len(t["stops"]) >= 2:
                out[day].append(t)
            if i % 500 == 0:
                print(f"  列車頁 {i}/{len(tjobs)}｜失敗 {len(FAILS)}", flush=True)

    total = sum(len(v) for v in out.values())
    print(f"✅ 取得 平日 {len(out['weekday'])} / 休日 {len(out['holiday'])}｜失敗 {len(FAILS)}")
    if total == 0:
        print("❌ 0 班，不寫檔")
        sys.exit(1)
    if len(FAILS) > 0.03 * max(1, len(tjobs)):
        print("⚠️ 失敗率 >3%，請檢查", FAILS[:5])
    with open(JSON_DIR / "raw_timetable.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print(f"📄 {JSON_DIR / 'raw_timetable.json'}")


if __name__ == "__main__":
    main()
