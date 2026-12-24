#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 九州旅客鉄道 (JR 九州) 在來線拓樸

資料源：日文維基百科各法定路線條目的車站表（站名＋累計営業キロ）。每段明確指定起訖站，
彼此不重疊；博多–吉塚、宮崎–田吉 這類列車實際走別線的共用區間歸幹線，由 view_presets 組合。
站 id 以站名共用（九州內沒有同名異站，已用駅探車站代碼確認）。

用法：py data/Japan/JR_Kyushu/script/build_topology.py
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
    ("kanmon", "山陽本線(下関-門司)", "山陽本線", "KM", "下関", "門司"),
    ("kagoshima_main_n", "鹿児島本線(門司港-八代)", "鹿児島本線", "KG", "門司港", "八代"),
    ("kagoshima_main_s", "鹿児島本線(川内-鹿児島)", "鹿児島本線", "KG", "川内", "鹿児島"),
    ("nippo_main", "日豊本線(小倉-鹿児島)", "日豊本線", "NP", "小倉", "鹿児島"),
    ("nagasaki_main", "長崎本線(鳥栖-長崎)", "長崎本線", "NG", "鳥栖", "長崎"),
    ("nagasaki_old", "長崎本線(喜々津-長与-浦上)", "長崎本線", "NG", "喜々津", "浦上"),
    ("sasebo", "佐世保線", "佐世保線", "SB", "江北", "佐世保"),
    ("omura", "大村線", "大村線", "OM", "早岐", "諫早"),
    ("kyudai", "久大本線", "久大本線", "KD", "久留米", "大分"),
    ("hohi", "豊肥本線", "豊肥本線", "HH", "大分", "熊本"),
    ("hisatsu", "肥薩線", "肥薩線", "HS", "八代", "隼人"),
    ("misumi", "三角線", "三角線", "MS", "宇土", "三角"),
    ("ibusuki", "指宿枕崎線", "指宿枕崎線", "IB", "鹿児島中央", "枕崎"),
    ("kitto", "吉都線", "吉都線", "KT", "吉松", "都城"),
    ("nichinan", "日南線", "日南線", "NN", "南宮崎", "志布志"),
    ("miyazaki_airport", "宮崎空港線", "宮崎空港線", "MA", "田吉", "宮崎空港"),
    ("chikuho", "筑豊本線", "筑豊本線", "CH", "若松", "原田"),
    ("sasaguri", "篠栗線", "篠栗線", "SG", "桂川", "吉塚"),
    ("gotoji", "後藤寺線", "後藤寺線", "GT", "新飯塚", "田川後藤寺"),
    ("hitahikosan", "日田彦山線", "日田彦山線", "HK", "城野", "添田"),
    ("hitahikosan_brt", "日田彦山線BRT", "日田彦山線BRT", "HK", "添田", "日田"),
    ("kashii", "香椎線", "香椎線", "KS", "西戸崎", "宇美"),
    ("chikuhi_e", "筑肥線(姪浜-唐津)", "筑肥線", "CK", "姪浜", "唐津"),
    ("chikuhi_w", "筑肥線(山本-伊万里)", "筑肥線", "CK", "山本", "伊万里"),
    ("karatsu", "唐津線", "唐津線", "KR", "久保田", "西唐津"),
]
VIA = {"nagasaki_old": "長与"}          # 起訖站相同的新舊線以中間站區分
SKIP = {"東小倉", "浜小倉", "JR貝塚", "バルーンさが"}      # 貨物站；バルーンさが 只在熱氣球大會期間營業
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
                ids[n] = f"JRK_{prefix}{count[prefix]:02d}"
            stations.append({"id": ids[n], "name": n, "km": km})
        segments.append({"id": sid, "name": name, "stations": stations})
        print(f"  {name}: {len(stations)} 站 {stations[-1]['km']} km")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"operator_id": "JR_Kyushu", "segments": segments}, f, ensure_ascii=False, indent=1)
    print(f"✅ {len(segments)} 段、{len(ids)} 站 → {OUT}")


if __name__ == "__main__":
    main()
