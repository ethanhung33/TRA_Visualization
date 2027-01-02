#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大井川鐵道官網的時刻表與運轉日 → raw/raw_official.json（網頁本身也存在 raw/）

  py timetable.py            重新下載再解析
  py timetable.py --parse    只解析已下載的網頁

官網把運轉日逐日列出、時刻表是一般的 HTML 表格，所以不用駅探。
"""
import json
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAW = Path(__file__).resolve().parent.parent / "raw"
PAGES = {
    "main": "https://daitetsu.jp/ft_main",                  # 本線時刻表＋各列車的運轉日
    "abt": "https://daitetsu.jp/abt",                       # 井川線時刻表
    "change0313": "https://daitetsu.jp/archives/337991",    # 2027-03-13 起 4004M 改時刻
    "closure0215": "https://daitetsu.jp/ft_main_bassai",    # 2027-02-15～19 伐木，部分區間停駛
    "extra0110": "https://daitetsu.jp/archives/338153",     # 2027-01-10 臨時電車「直行」
}


def grid(table):
    """HTML 表格 → 二維文字（展開 rowspan、colspan）"""
    cells = {}
    for r, tr in enumerate(table.select("tr")):
        c = 0
        for td in tr.find_all(["th", "td"]):
            while (r, c) in cells:
                c += 1
            w = int(td.get("colspan", 1))
            for i in range(int(td.get("rowspan", 1))):
                for j in range(w):
                    cells[r + i, c + j] = td.get_text("", strip=True)
            c += w
    rows, cols = max(k[0] for k in cells) + 1, max(k[1] for k in cells) + 1
    return [[cells.get((r, c), "") for c in range(cols)] for r in range(rows)]


def parse_main(soup):
    """本線的表：每欄一班車 {no, kind, name, op, rows: [[站, 着/発/空白, 文字]]}"""
    out = []
    for table in soup.select("table.ott-table"):
        for e in table.select(".ott-cellnote, .ott-kana"):
            e.decompose()
        head = table.select_one(".ott-r-head").select("td")
        names = table.select_one(".ott-r-name").select("td")
        cols = [{"no": h.select_one(".ott-no").get_text(strip=True), "kind": h.select_one(".ott-type").get_text(strip=True),
                 "name": n.get_text("", strip=True), "op": h["data-ott-op"], "rows": []} for h, n in zip(head, names, strict=True)]
        for tr in table.select(".ott-r-stop"):
            name, ad = tr.select_one(".ott-sta").get_text(strip=True), tr.select_one(".ott-ad")
            tds = tr.select("td")
            if len(tds) != len(cols):        # 千頭：合併成不通區間說明的列
                continue
            for col, td in zip(cols, tds):
                col["rows"].append([name, ad.get_text(strip=True) if ad else "", td.get_text(strip=True)])
        out.append(cols)
    return out


def main():
    RAW.mkdir(exist_ok=True)
    if "--parse" not in sys.argv:
        for key, url in PAGES.items():
            r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            (RAW / f"{key}.html").write_text(r.text, encoding="utf-8")
            print(f"⬇️ {url}")
            time.sleep(2)
    soup = {k: BeautifulSoup((RAW / f"{k}.html").read_text(encoding="utf-8"), "html.parser") for k in PAGES}

    days = json.loads(soup["main"].select_one("#ott-opdays").string)["groups"]
    main_tables = parse_main(soup["main"])
    data = {
        "sources": PAGES,
        "main": main_tables,
        "days": {k: g["dates"] for k, g in days.items()},
        "abt": [g for g in map(grid, soup["abt"].select("table.abt-timetable")) if g[0][0] == "列車番号"],
        "closure0215": [grid(t) for t in soup["closure0215"].select("table.tt")],   # 15～18 日 下り、上り，19 日 下り、上り
        "extra0110": [g for g in map(grid, soup["extra0110"].select("table.dr-t")) if g[0][0] == "種別"],
        "change0313": next(grid(t) for t in soup["change0313"].select("table") if "3月13日" in t.get_text()),
    }
    sizes = {"main": len(data["main"]), "abt": len(data["abt"]), "closure0215": len(data["closure0215"]), "extra0110": len(data["extra0110"])}
    if sizes != {"main": 2, "abt": 2, "closure0215": 4, "extra0110": 2}:
        sys.exit(f"❌ 網頁的表格數量變了，未寫檔：{sizes}")
    unknown = {c["op"] for t in main_tables for c in t} - set(days) - {"daily"}
    if unknown:
        sys.exit(f"❌ 沒有運轉日的代碼：{unknown}")
    (RAW / "raw_official.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("✅ raw_official.json", [len(t) for t in main_tables], {k: len(v) for k, v in data["days"].items()})


if __name__ == "__main__":
    main()
