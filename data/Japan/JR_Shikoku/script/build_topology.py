#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 四国旅客鉄道 (JR 四國) 在來線拓樸

資料源：日文維基百科各路線條目的車站表（站名＋累計営業キロ）。
予讃線 向井原–伊予大洲 分兩段：經內子的新線（含內子線）與經伊予長浜的海線。

用法：py data/Japan/JR_Shikoku/script/build_topology.py
"""
import re
import sys
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from wikitable import table_to_grid, flat_columns      # noqa: E402
from jp_station_name import clean_station_name         # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

OUT = Path(__file__).parent.parent / "json" / "topology.json"
WIKI = "https://ja.wikipedia.org/wiki/"
HEADERS = {"User-Agent": "Mozilla/5.0 (station table reader)"}

# (segment id, 名稱, 維基條目, id 前綴, 起站, 訖站)；順序＝站 id 指派優先序
SEGMENTS = [
    ("yosan", "予讃線(高松-宇和島)", "予讃線", "YS", "高松", "宇和島"),
    ("yosan_sea", "予讃線(向井原-伊予長浜-伊予大洲)", "予讃線", "YS", "向井原", "伊予大洲"),
    ("dosan", "土讃線", "土讃線", "DS", "多度津", "窪川"),
    ("kotoku", "高徳線", "高徳線", "KT", "高松", "徳島"),
    ("naruto", "鳴門線", "鳴門線", "NR", "池谷", "鳴門"),
    ("tokushima", "徳島線", "徳島線", "TK", "佃", "佐古"),
    ("mugi", "牟岐線", "牟岐線", "MG", "徳島", "阿波海南"),
    ("yodo", "予土線(窪川-北宇和島)", "予土線", "YD", "若井", "北宇和島"),
    ("seto_ohashi", "本四備讃線(児島-宇多津)", "本四備讃線", "SO", "児島", "宇多津"),
]
VIA = {"yosan": "内子", "yosan_sea": "伊予長浜"}
SKIP = set()
BAD = ("信号場", "操車場", "貨物", "廃止", "分岐")
NUM = re.compile(r"\d+(?:\.\d+)?")


def soup_of(title):
    for _ in range(3):
        try:
            r = requests.get(WIKI + title, headers=HEADERS, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception:
            time.sleep(2)
    sys.exit(f"❌ 維基條目抓取失敗：{title}")


def tables(soup):
    """→ [[(站名, km|None)]]；km 取「累計」或「通算」欄。"""
    out = []
    for tb in soup.find_all("table", class_="wikitable"):
        if "駅名" not in tb.get_text():
            continue
        grid, is_th = table_to_grid(tb)
        if len(grid) < 3:
            continue
        cols, depth = flat_columns(grid, is_th)
        cols = [re.sub(r"\s", "", c) for c in cols]
        nm = [i for i, c in enumerate(cols) if "駅名" in c]
        km = [i for i, c in enumerate(cols) if "キロ" in c and ("累計" in c or "通算" in c)] or \
             [i for i, c in enumerate(cols) if "キロ" in c and "駅間" not in c]
        if not nm or not km:
            continue
        # 松山–宇和島 的表有「向井原起算／內子經由／長浜經由」多個累計欄 → 取數字最齊的（內子經由）
        km.sort(key=lambda i: -sum(bool(NUM.search(r[i])) for r in grid[depth:] if i < len(r)))
        rows = []
        for row in grid[depth:]:
            if max(nm[0], km[0]) >= len(row) or any(b in row[nm[0]] for b in BAD):
                continue
            name, m = clean_station_name(row[nm[0]]), NUM.search(row[km[0]].replace(",", ""))
            if name and name not in SKIP and (m or row[km[0]].strip() in "－―-—"):
                if not rows or rows[-1][0] != name:
                    rows.append((name, float(m.group(0)) if m else None))
        if len(rows) >= 2:
            out.append(rows)
    return out


def stitch(tabs, start, end, via=None):
    """從含 start 的表開始，表尾站＝下一張表首站且里程相同時接續，直到 end。"""
    for i, t in enumerate(tabs):
        names = [n for n, _ in t]
        if start not in names:
            continue
        rows = t[names.index(start):]
        for u in tabs[i + 1:]:
            if end in [n for n, _ in rows]:
                break
            if u[0] == rows[-1]:
                rows = rows + u[1:]
        names = [n for n, _ in rows]
        if end in names:
            rows = rows[:names.index(end) + 1]
            kms = [k for _, k in rows if k is not None]
            if len(rows) > 1 and (via is None or via in names) and all(a < b for a, b in zip(kms, kms[1:])):
                return rows
    return None


def fill(rows):
    """沒有里程的站（BRT 部分停靠站）在前後站之間等距內插。"""
    km = [k for _, k in rows]
    for i, k in enumerate(km):
        if k is None:
            j = next(x for x in range(i, len(km)) if km[x] is not None)
            km[i] = km[i - 1] + (km[j] - km[i - 1]) / (j - i + 1)
    return [(n, round(k - km[0], 1)) for (n, _), k in zip(rows, km)]


def main():
    titles = sorted({s[2] for s in SEGMENTS})
    with ThreadPoolExecutor(4) as ex:
        tabs = dict(zip(titles, map(tables, ex.map(soup_of, titles))))
    ids, count, segments = {}, {}, []
    for sid, name, title, prefix, a, b in SEGMENTS:
        rows = stitch(tabs[title], a, b, VIA.get(sid))
        if not rows:
            sys.exit(f"❌ {name}: 找不到 {a}–{b} 的連續車站表")
        rows = fill(rows)
        if sid == "yodo":            # 若井起算；列車都從窪川發車（窪川–若井 4.4 km 屬土佐くろしお鉄道）
            rows = [("窪川", 0.0)] + [(n, round(km + 4.4, 1)) for n, km in rows]
        stations = []
        for n, km in rows:
            if n not in ids:
                count[prefix] = count.get(prefix, 0) + 1
                ids[n] = f"JRS_{prefix}{count[prefix]:02d}"
            stations.append({"id": ids[n], "name": n, "km": km})
        segments.append({"id": sid, "name": name, "stations": stations})
        print(f"  {name}: {len(stations)} 站 {stations[-1]['km']} km")
    # マリンライナー 走三角線直接進坂出，不經宇多津站（里程照營業キロ：經宇多津計算）
    segments.append({"id": "seto_sakaide", "name": "本四備讃線(児島-坂出)", "stations": [
        {"id": ids["児島"], "name": "児島", "km": 0.0}, {"id": ids["坂出"], "name": "坂出", "km": 22.7}]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"operator_id": "JR_Shikoku", "segments": segments}, f, ensure_ascii=False, indent=1)
    print(f"✅ {len(segments)} 段、{len(ids)} 站 → {OUT}")


if __name__ == "__main__":
    main()
