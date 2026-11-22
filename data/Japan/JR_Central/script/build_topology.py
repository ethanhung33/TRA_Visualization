#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 東海旅客鉄道 (JR Central) 拓樸建置

資料源：日文維基百科各「法定路線」條目的駅一覧表格（站名 + 累計営業キロ）。

為什麼用法定路線而不是官方時刻表的營運路線名？
  官方時刻表站（jreast-timetable.jp）的路線是**營運系統名**（宇都宮線・京浜東北線・
  埼京線・湘南新宿ライン…），彼此大量重疊（宇都宮線 ⊂ 東北本線、京浜東北線 ⊂
  東北本線+東海道本線）。topology 的 segment 必須**互不重疊**，否則 convert 階段
  以「站名交集」派段時，同一班車會被複製到多個 segment。
  因此：topology = 法定路線（互不重疊地分割路網），營運系統名只用在 setting.json
  的 view_presets（可用 {id, start, end} 組合出宇都宮線・山手線環狀等視圖）。

共用站 id：以「站名」為鍵全域共用（GLOBAL_STATION_ID_MAP），使跨線直通車在前端
能正確接續、分岔站能被偵測（比照 JR_West / TRA 作法）。

輸出：json/topology.json
"""
import sys
import re
import json
import time
import unicodedata
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).parent))
from wikitable import table_to_grid, flat_columns

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
JSON_DIR.mkdir(parents=True, exist_ok=True)

WIKI = "https://ja.wikipedia.org/wiki/"
HEADERS = {"User-Agent": "TRA-Visualization/1.0 (personal railway diagram project)"}
SESSION = requests.Session()
SESSION.headers.update(HEADERS)

# ==========================================================================
# 法定路線清單： (segment_id, 日文線名, 維基條目, 站 id 前綴)
# 順序 = id 指派優先序：先幹線，共用站由幹線取得 id。
# ==========================================================================
LINES = [
    ("tokaido_main_line_s", "東海道本線(熱海-豊橋)", "東海道線 (静岡地区)", "TKD"),
    ("tokaido_main_line",   "東海道本線(豊橋-米原)", "東海道線 (名古屋地区)", "TKD"),
    ("chuo_main_line",      "中央本線(名古屋-中津川)", "中央線 (名古屋地区)", "CHU"),
    ("chuo_main_line_n",    "中央本線(中津川-塩尻)", "中央本線", "CHU"),
    ("kansai_main_line",    "関西本線(名古屋-亀山)", "関西線 (名古屋地区)", "KAN"),
    ("kisei_main_line",     "紀勢本線(亀山-新宮)", "紀勢本線", "KIS"),
    ("takayama_main_line",  "高山本線(岐阜-猪谷)", "高山本線", "TKY"),
    ("iida_line",           "飯田線",   "飯田線",   "IID"),
    ("minobu_line",         "身延線",   "身延線",   "MNB"),
    ("gotemba_line",        "御殿場線", "御殿場線", "GTB"),
    ("taita_line",          "太多線",   "太多線",   "TAI"),
    ("taketoyo_line",       "武豊線",   "武豊線",   "TTY"),
    ("meisho_line",         "名松線",   "名松線",   "MSH"),
    ("sangu_line",          "参宮線",   "参宮線",   "SNG"),
]

REQUIRE_STATION = {}

TRIM_RANGE = {
    "chuo_main_line_n": ("中津川", "塩尻"),
    "kansai_main_line": ("名古屋", "亀山"),
    "kisei_main_line": ("亀山", "新宮"),
    "takayama_main_line": ("岐阜", "猪谷"),
}

MANUAL_SEGMENTS = [
    # 東海道本線 美濃赤坂支線（維基名古屋地区條目無表）
    {"id": "tokaido_mino_akasaka", "name": "東海道本線(大垣-美濃赤坂)",
     "prefix": "TKD", "stations": [("大垣", 0.0), ("荒尾", 3.4), ("美濃赤坂", 5.0)]},
]
PREPEND_STATION = {}
DROP_SEGMENTS = set()
KM_OVERRIDE = {}
CLOSE_LOOP = {}
MERGE_SOURCES = {}

SKIP_STATIONS = {"東海道本線(熱海-豊橋)": ("西浜松",)}   # 貨物駅   # 目前無需排除；BAD_TOKENS 已濾掉信号場/貨物駅等非旅客站

BAD_TOKENS = ("この間", "信号場", "操車場", "貨物", "廃止", "臨時", "分岐", "起点", "終点", "区間")
NUM_RE = re.compile(r"\d+(?:\.\d+)?")   # 不加錨點：需能從『東京から39.2』抓出 39.2

GLOBAL_STATION_ID_MAP = {}
PREFIX_COUNTER = {}

# 同名異站 (HOMONYMS)：站 id 以站名全域共用，同名但實體不同的站會被併成同一個 id
# （曾造成 根岸線 的列車在 只見線 視圖的「根岸」列畫出一整排停靠點）。
# 列在這裡的 (prefix, 站名) 另編獨立 id；站名（顯示用）不變。
HOMONYMS = set()


from station_name import clean_station_name   # noqa: E402  三支腳本共用同一規則


def parse_km(s):
    """取出格內第一個數字。維基常在起點站的累計格寫成『東京から39.2』
    （総武本線 千葉站即如此），純數字比對會整列漏掉。"""
    m = NUM_RE.search(str(s).replace(",", ""))
    return float(m.group(0)) if m else None


def get_soup(title):
    for attempt in range(3):
        try:
            r = SESSION.get(WIKI + title, timeout=30)
            r.raise_for_status()
            return BeautifulSoup(r.text, "html.parser")
        except Exception:
            if attempt == 2:
                return None
            time.sleep(2)
    return None


def extract_station_tables(soup, jp_name):
    """回傳所有合格車站表解析出的 [(name, km)] 清單（依文件順序，一表一組）。"""
    out = []
    need = REQUIRE_STATION.get(jp_name)
    for tb in soup.find_all("table", class_="wikitable"):
        raw = tb.get_text()
        if "駅名" not in raw:
            continue
        if need and need not in raw:
            continue
        grid, is_th = table_to_grid(tb)
        if len(grid) < 3:
            continue
        cols, depth = flat_columns(grid, is_th)

        nm = [i for i, c in enumerate(cols) if "駅名" in c]
        if not nm:
            continue
        cum = [i for i, c in enumerate(cols)
               if ("営業キロ" in c or "キロ" in c) and "累計" in c]
        gap = [i for i, c in enumerate(cols)
               if ("営業キロ" in c or "キロ" in c) and "駅間" in c]
        plain = [i for i, c in enumerate(cols) if "営業キロ" in c or "キロ程" in c]

        if cum:
            kind, kidx = "cum", cum[0]
        elif [i for i in plain if i not in gap]:
            kind, kidx = "cum", [i for i in plain if i not in gap][0]
        elif gap:
            kind, kidx = "gap", gap[0]
        else:
            continue

        rows, running = [], 0.0
        for r in range(depth, len(grid)):
            row = grid[r]
            if max(kidx, nm[0]) >= len(row):
                continue
            name = clean_station_name(row[nm[0]])
            if not name or any(b in row[nm[0]] for b in BAD_TOKENS):
                continue
            if name in SKIP_STATIONS.get(jp_name, ()):  # noqa: E713
                continue
            km = parse_km(row[kidx])
            if km is None:
                continue
            if kind == "gap":
                running += km
                km = round(running, 2)
            rows.append((name, km))

        if len(rows) >= 3:
            out.append(rows)
    return out


def dedupe_keep_order(rows):
    seen, out = set(), []
    for name, km in rows:
        if name in seen:
            continue
        seen.add(name)
        out.append((name, km))
    return out


def split_monotonic(rows):
    """把 (name, km) 序列切成單調遞增的連續段。
    多區間路線（信越本線 高崎-横川 / 篠ノ井-長野 / 直江津-新潟）在維基是分開的表格，
    里程各自從 0 起算 → 合併後不單調，須切段。"""
    runs, cur = [], []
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


def merge_extra(primary, extra):
    """把 extra 的車站聯集進 primary（皆為 [(name, km)]，km 原點可不同）。

    以兩表共用站做兩點線性對位：km_primary ≈ a * km_extra + b。共用站取 primary 的
    里程為準，extra 獨有的站用換算後的里程插入，最後依里程排序。
    共用站不足 2 個時無法對位 → 放棄合併（回傳 primary 原樣）。
    """
    pmap = dict(primary)
    shared = [(pmap[n], km) for n, km in extra if n in pmap]
    if len(shared) < 2:
        return primary, 0
    (p1, e1), (p2, e2) = shared[0], shared[-1]
    if e2 == e1:
        return primary, 0
    a = (p2 - p1) / (e2 - e1)
    b = p1 - a * e1

    merged = dict(primary)
    added = 0
    for n, km in extra:
        if n in merged:
            continue
        merged[n] = round(a * km + b, 2)
        added += 1
    rows = sorted(merged.items(), key=lambda kv: kv[1])
    # 對位後里程若落在主表範圍外一大截，視為對位失敗
    lo, hi = min(pmap.values()), max(pmap.values())
    if rows[0][1] < lo - 5 or rows[-1][1] > hi + 5:
        return primary, 0
    return rows, added


def trim_runs(runs, start, end):
    """只留下同時含 start 與 end 的那個 run，並裁成 start..end（含）。"""
    for run in runs:
        names = [n for n, _ in run]
        if start in names and end in names:
            i, j = names.index(start), names.index(end)
            if i > j:
                i, j = j, i
            return [run[i:j + 1]]
    return []


def assign_id(prefix, name):
    """站 id 全域以站名共用；未見過才新編號。HOMONYMS 內的同名異站另立鍵。"""
    key = f"{name}@{prefix}" if (prefix, name) in HOMONYMS else name
    if key in GLOBAL_STATION_ID_MAP:
        return GLOBAL_STATION_ID_MAP[key]
    PREFIX_COUNTER[prefix] = PREFIX_COUNTER.get(prefix, 0) + 1
    sid = f"JRC_{prefix}_{PREFIX_COUNTER[prefix]:03d}"
    GLOBAL_STATION_ID_MAP[key] = sid
    return sid


def main():
    print(f"🗺️  建置 JR 東海拓樸（{len(LINES)} 條法定路線）\n")

    # 併發抓維基（限速友善：8 workers）
    pages = {}
    extra_titles = {w for srcs in MERGE_SOURCES.values() for w, _, _ in srcs}
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(get_soup, wiki): seg for seg, jp, wiki, pre in LINES}
        futs.update({ex.submit(get_soup, w): "extra:" + w for w in extra_titles})
        for f in as_completed(futs):
            pages[futs[f]] = f.result()

    segments, report = [], []
    for seg_id, jp, wiki, prefix in LINES:      # 依 LINES 順序處理，保證 id 優先序
        soup = pages.get(seg_id)
        if soup is None:
            report.append((jp, "FETCH_FAIL", 0))
            continue

        tables = extract_station_tables(soup, jp)
        if not tables:
            report.append((jp, "NO_TABLE", 0))
            continue

        # 每張合格表格＝一個連續區間；**不跨表去重**，因為分岔/支線的交會站
        # （如成田線 我孫子支線的「成田」）本來就該同時出現在兩個 segment 裡，
        # 前端正是靠共用站 id 偵測分岔。只在表格內部去重、再切單調段。
        runs = []
        for t in tables:
            # 中央本線 塩尻–名古屋 表的累計キロ是「名古屋から」遞減 → 反轉成遞增
            if len(t) >= 2 and t[-1][1] < t[0][1]:
                t = t[::-1]
            runs.extend(split_monotonic(dedupe_keep_order(t)))
        if not runs:
            report.append((jp, "NOT_MONOTONIC", 0))
            continue

        # 丟掉「站集合被更長 run 完全包含」的冗餘 run（維基常有貨物支線/舊線小表）。
        # 以長度序判斷包含關係，但輸出仍保留原本的文件順序（里程/ id 才會南→北遞增）。
        order = {id(r): i for i, r in enumerate(runs)}
        kept = []
        for run in sorted(runs, key=len, reverse=True):
            names = {n for n, _ in run}
            if any(names <= {n for n, _ in k} for k in kept):
                continue
            kept.append(run)
        runs = sorted(kept, key=lambda r: order[id(r)])

        if seg_id in TRIM_RANGE:
            runs = trim_runs(runs, *TRIM_RANGE[seg_id])
            if not runs:
                report.append((jp, "TRIM_MISS", 0))
                continue

        # 並行複線：把電車線/緩行線的專屬站聯集進來（只作用在最長的 run）
        merged_note = ""
        if seg_id in MERGE_SOURCES and runs:
            main_i = max(range(len(runs)), key=lambda i: len(runs[i]))
            for wiki_extra, s_from, s_to in MERGE_SOURCES[seg_id]:
                esoup = pages.get("extra:" + wiki_extra)
                if esoup is None:
                    continue
                etabs = extract_station_tables(esoup, wiki_extra)
                eruns = []
                for t in etabs:
                    eruns.extend(split_monotonic(dedupe_keep_order(t)))
                picked = trim_runs(eruns, s_from, s_to)
                if not picked:
                    continue
                runs[main_i], n_add = merge_extra(runs[main_i], picked[0])
                merged_note += f"+{n_add}"

        total = 0
        for i, run in enumerate(runs):
            sid = seg_id if len(runs) == 1 else f"{seg_id}_{i + 1}"
            if sid in DROP_SEGMENTS:
                continue
            if sid in PREPEND_STATION:          # 以最終 segment id 為鍵
                run = PREPEND_STATION[sid] + run
            if sid in CLOSE_LOOP:               # 環狀線：段尾補回起站使鏈閉合
                back_to, leg = CLOSE_LOOP[sid]
                run = run + [(back_to, run[-1][1] + leg)]
            name = jp if len(runs) == 1 else f"{jp}({run[0][0]}-{run[-1][0]})"
            base = run[0][1]
            stations = [{"id": assign_id(prefix, n),
                         "name": n,
                         "km": round(km - base, 2)} for n, km in run]
            for st in stations:
                st["km"] = KM_OVERRIDE.get(sid, {}).get(st["name"], st["km"])
            segments.append({"id": sid, "name": name, "stations": stations})
            total += len(stations)
        report.append((jp, f"OK x{len(runs)}{merged_note}", total))

    for ms in MANUAL_SEGMENTS:
        segments.append({
            "id": ms["id"], "name": ms["name"],
            "stations": [{"id": assign_id(ms["prefix"], n), "name": n, "km": km}
                         for n, km in ms["stations"]],
        })
        report.append((ms["name"], "OK manual", len(ms["stations"])))

    topo = {"operator_id": "JR_Central", "segments": segments}
    out = JSON_DIR / "topology.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(topo, f, ensure_ascii=False, indent=1)

    ok = [r for r in report if r[1].startswith("OK")]
    bad = [r for r in report if not r[1].startswith("OK")]
    print(f"✅ {len(ok)}/{len(LINES) + len(MANUAL_SEGMENTS)} 路線成功｜"
          f"segment {len(segments)} 個｜"
          f"唯一車站 {len(GLOBAL_STATION_ID_MAP)} 個")
    for jp, st, n in report:
        flag = "  " if st.startswith("OK") else "❌"
        print(f"  {flag} {jp:8s} {st:14s} {n:3d} 站")
    if bad:
        print(f"\n⚠️  {len(bad)} 條線需檢查：{[b[0] for b in bad]}")
    print(f"\n📄 已輸出 {out}")


if __name__ == "__main__":
    main()
