#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 北海道旅客鉄道 (JR 北海道) 在來線拓樸

資料源：日文維基百科各法定路線條目的車站表（站名＋累計営業キロ）。每段明確指定起訖站，
彼此不重疊；白石–札幌（千歳線列車）、旭川–新旭川（石北本線列車）這類共用區間歸幹線，
由 view_presets 組合。站 id 以站名共用。

用法：py data/Japan/JR_Hokkaido/script/build_topology.py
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
    ("hakodate", "函館本線(函館-旭川)", "函館本線", "HD", "函館", "旭川"),
    ("hakodate_sawara", "函館本線 砂原支線(大沼-森)", "函館本線", "HD", "大沼", "森"),
    ("chitose", "千歳線(沼ノ端-白石)", "千歳線", "CT", "沼ノ端", "白石"),
    ("chitose_airport", "千歳線(新千歳空港-南千歳)", "千歳線", "CT", "新千歳空港", "南千歳"),
    ("muroran", "室蘭本線(長万部-岩見沢)", "室蘭本線", "MR", "長万部", "岩見沢"),
    ("muroran_branch", "室蘭本線(室蘭-東室蘭)", "室蘭本線", "MR", "室蘭", "東室蘭"),
    ("hidaka", "日高本線", "日高本線", "HK", "苫小牧", "鵡川"),
    ("sekisho", "石勝線", "石勝線", "SK", "南千歳", "新得"),
    ("nemuro_w", "根室本線(滝川-富良野)", "根室本線", "NM", "滝川", "富良野"),
    ("nemuro_e", "根室本線(新得-根室)", "根室本線", "NM", "新得", "根室"),
    ("furano", "富良野線", "富良野線", "FR", "旭川", "富良野"),
    ("sassho", "札沼線(学園都市線)", "札沼線", "SS", "桑園", "北海道医療大学"),
    ("soya", "宗谷本線", "宗谷本線", "SY", "旭川", "稚内"),
    ("sekihoku", "石北本線", "石北本線", "SH", "新旭川", "網走"),
    ("senmo", "釧網本線", "釧網本線", "SM", "東釧路", "網走"),
]
# 函館本線 藤城支線：下行專用、中間無站，維基的車站表沒有列；營業里程與經新函館北斗相同（七飯–大沼）
FUJISHIRO = ("fujishiro", "函館本線 藤城支線(七飯-大沼)", "七飯", "大沼")
VIA = {"hakodate": "大沼公園", "hakodate_sawara": "渡島砂原"}
SKIP = {"陣屋町", "北旭川", "Fビレッジ"}      # 貨物站；Fビレッジ 尚未開業（預定 2028 年）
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
        stations = []
        for n, km in fill(rows):
            if n not in ids:
                count[prefix] = count.get(prefix, 0) + 1
                ids[n] = f"JRH_{prefix}{count[prefix]:02d}"
            stations.append({"id": ids[n], "name": n, "km": km})
        segments.append({"id": sid, "name": name, "stations": stations})
        print(f"  {name}: {len(stations)} 站 {stations[-1]['km']} km")
        if sid == "hakodate":
            fid, fname, fa, fb = FUJISHIRO
            km = {s["name"]: s["km"] for s in stations}
            segments.append({"id": fid, "name": fname, "separate_track": True, "stations": [
                {"id": ids[fa], "name": fa, "km": 0.0}, {"id": ids[fb], "name": fb, "km": round(km[fb] - km[fa], 1)}]})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"operator_id": "JR_Hokkaido", "segments": segments}, f, ensure_ascii=False, indent=1)
    print(f"✅ {len(segments)} 段、{len(ids)} 站 → {OUT}")


if __name__ == "__main__":
    main()
