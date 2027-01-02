#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wiki_topology.py — 從日文維基「駅一覧」表建單純路線的 topology.json（共用）

適用一條線＝一個 segment 的系統（北陸の第三セクター等）；多路線、需要聯集/裁切/手動段的
大系統請用各自的 build_topology.py（見 data/Japan/JR_East、JR_Central）。

用法（各系統 script/build_topology.py）：
    import wiki_topology
    wiki_topology.build(JSON_DIR, "IR_Ishikawa", "IR", [("ir_line", "IRいしかわ鉄道線", "IRいしかわ鉄道線")])
"""
import re
import sys
import json
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from wikitable import table_to_grid, flat_columns   # noqa: E402
from jp_station_name import clean_station_name      # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

WIKI = "https://ja.wikipedia.org/wiki/"
HEADERS = {"User-Agent": "TRA-Visualization/1.0 (personal railway diagram project)"}
BAD_TOKENS = ("分界点", "信号場", "操車場", "貨物", "廃止", "臨時", "分岐", "起点", "終点", "区間", "この間")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def get_soup(title):
    for attempt in range(3):
        try:
            r = requests.get(WIKI + title, headers=HEADERS, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception:
            time.sleep(2)
    return None


def station_runs(soup):
    """所有車站表 → [(name, km)] 單調遞增的連續段（遞減表自動反轉）。"""
    runs = []
    for tb in soup.find_all("table", class_="wikitable"):
        if "駅名" not in tb.get_text():
            continue
        grid, is_th = table_to_grid(tb)
        if len(grid) < 3:
            continue
        cols, depth = flat_columns(grid, is_th)
        if not any("キロ" in c for c in cols):          # 表頭寫「駅間距離(km)」「累計距離(km)」的（富士急行線）
            cols = [c.replace("距離", "キロ") for c in cols]
        nm = [i for i, c in enumerate(cols) if "駅名" in c]
        cum = [i for i, c in enumerate(cols) if "キロ" in c and "累計" in c]
        plain = [i for i, c in enumerate(cols) if ("営業キロ" in c or "キロ程" in c) and "駅間" not in c]
        gap = [i for i, c in enumerate(cols) if "キロ" in c and "駅間" in c]
        if not nm or not (cum or plain or gap):
            continue
        # 「駅名」表頭跨兩欄、左欄是舊線名之類的合併儲存格（秋田内陸線）：改取真正的站名欄
        kinds = [len({row[i] for row in grid[depth:]}) for i in nm]
        if kinds[0] * 2 < max(kinds):
            nm = [nm[kinds.index(max(kinds))]]
        kind, kidx = ("gap", gap[0]) if not (cum or plain) else ("cum", (cum or plain)[0])
        rows, running, seen = [], 0.0, set()
        for row in grid[depth:]:
            if max(kidx, nm[0]) >= len(row) or any(b in row[nm[0]] for b in BAD_TOKENS):
                continue
            name = re.sub(r"停留場$", "", clean_station_name(row[nm[0]]))   # 福井鉄道 路面區間
            m = NUM_RE.search(str(row[kidx]).replace(",", ""))
            if not name or not m or name in seen:
                continue
            km = float(m.group(0))
            if kind == "gap":
                running += km
                km = round(running, 2)
            seen.add(name)
            rows.append((name, km))
        if len(rows) >= 2 and rows[-1][1] < rows[0][1]:
            rows = rows[::-1]
        cur = []
        for item in rows:
            if cur and item[1] < cur[-1][1]:
                if len(cur) >= 2:
                    runs.append(cur)
                cur = [item]
            else:
                cur.append(item)
        if len(cur) >= 2:
            runs.append(cur)
    return runs


def build(json_dir, operator_id, prefix, lines, skip=()):
    """lines = [(segment_id, 顯示名, 維基條目[, 必含站名集合]), ...]；每條取最長的連續段，
    有第 4 項時改取「含這些站」的最長段（同一條目的支線副表，如 福井鉄道 福井駅支線）。
    skip：排除的站名（貨物駅等）。"""
    segments, ids, cache = [], {}, {}
    for spec in lines:
        seg_id, name, wiki = spec[:3]
        need = set(spec[3]) if len(spec) > 3 else set()
        if wiki not in cache:
            cache[wiki] = get_soup(wiki)
        soup = cache[wiki]
        runs = [r for r in (station_runs(soup) if soup else []) if need <= {n for n, _ in r}]
        if not runs:
            print(f"❌ {name}：找不到車站表")
            continue
        run = max(runs, key=len)
        base = run[0][1]
        sts = []
        for n, km in run:
            if n in skip:
                continue
            ids.setdefault(n, f"{prefix}_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - base, 2)})
        segments.append({"id": seg_id, "name": name, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {sts[0]['name']}–{sts[-1]['name']} {sts[-1]['km']}km")
    out = Path(json_dir) / "topology.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"operator_id": operator_id, "segments": segments}, f, ensure_ascii=False, indent=1)
    print(f"📄 {out}")
