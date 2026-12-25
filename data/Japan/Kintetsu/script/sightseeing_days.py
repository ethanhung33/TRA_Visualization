#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sightseeing_days.py — 近鐵觀光特急（しまかぜ・あをによし・青の交響曲）的運行日

官方頁面只以月曆圖片公布運行日（有底色＝運行），而且不完全照「每週停一天」的規則
（例：しまかぜ 京都發著 2027 年 2 月只開 4 天），所以逐格讀圖片的底色。
青の交響曲 賞櫻期的黃色格＝臨時ダイヤ，時刻與平常不同，這裡不算運行日。

輸出 json/sightseeing_days.json：{key: {"published": [已公布的日期], "run": [運行日]}}，
convert_timetable.py 會讀。官方每隔幾個月公布新月份，重跑即可更新。

用法：py data/Japan/Kintetsu/script/sightseeing_days.py
"""
import calendar
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urljoin

import requests
from PIL import Image

OUT = Path(__file__).parent.parent / "json" / "sightseeing_days.json"
BASE = "https://www.kintetsu.co.jp/senden/"
SOURCES = {                         # key → (頁面, 月曆圖檔名的規則)
    "shimakaze_osaka": ("shimakaze/", r"[\w./-]*calendar/osaka_(\d{4})\.png"),
    "shimakaze_kyoto": ("shimakaze/", r"[\w./-]*calendar/kyoto_(\d{4})\.png"),
    "shimakaze_nagoya": ("shimakaze/", r"[\w./-]*calendar/nagoya_(\d{4})\.png"),
    "aoniyoshi": ("aoniyoshi/", r"[\w./-]*calendar/(\d{4})\.png"),
    "blue_symphony": ("blue_symphony/", r"[\w./-]*calendar/(\d{4})\.png"),
}
HEADER = (254, 234, 190)            # 星期列的底色
COLORS = {(255, 255, 255): "off", (223, 242, 252): "run", (255, 255, 0): "extra"}
HEADERS = {"User-Agent": "Mozilla/5.0"}


def read_month(png, year, month):
    """月曆圖 → {date: "off"/"run"/"extra"}；版面與預期不符時丟出 ValueError。"""
    img = Image.open(io.BytesIO(png)).convert("RGBA")
    bg = Image.new("RGBA", img.size, "white")
    bg.alpha_composite(img)
    px, (w, h) = bg.convert("RGB").load(), img.size
    weeks = calendar.Calendar(firstweekday=6).monthdatescalendar(year, month)
    top = max(y for y in range(h) if px[4, y] == HEADER) + 1        # 星期列下緣；以下等分成各週
    xs = [c * (w - 1) / 7 for c in range(8)]
    ys = [top + r * (h - 1 - top) / len(weeks) for r in range(len(weeks) + 1)]
    for y in ys[1:-1]:
        # 週數不符時格線會落在別處
        if not any(max(px[4, int(y) + k]) < 215 for k in (-2, -1, 0, 1, 2)):
            raise ValueError(f"{year}-{month}: 預期 {len(weeks)} 週，格線對不上")
    out = {}
    for r, week in enumerate(weeks):
        for c, d in enumerate(week):
            cell = Counter(px[x, y] for x in range(int(xs[c]) + 4, int(xs[c + 1]) - 3)
                           for y in range(int(ys[r]) + 4, int(ys[r + 1]) - 3))
            kind = COLORS.get(max((k for k in cell if k in COLORS), key=cell.get, default=None))
            if kind is None or (d.month != month and kind != "off"):
                raise ValueError(f"{d}: 讀不出底色或對錯格 {cell.most_common(3)}")
            if d.month == month:
                out[d] = kind
    return out


def main():
    result = {}
    for key, (page, pattern) in SOURCES.items():
        html = requests.get(BASE + page, headers=HEADERS, timeout=30).content.decode("utf-8", "replace")
        days = {}
        for m in sorted({(m[1], m[0]) for m in re.finditer(pattern, html)}):
            r = requests.get(urljoin(BASE + page, m[1]), headers=HEADERS, timeout=30)
            if r.status_code == 404:          # 頁面裡殘留的舊月份
                continue
            r.raise_for_status()
            days.update(read_month(r.content, 2000 + int(m[0][:2]), int(m[0][2:])))
        if not any(k == "run" for k in days.values()):
            sys.exit(f"❌ {key}: 讀不到運行日，不寫檔")
        result[key] = {"published": [d.isoformat() for d in sorted(days)],
                       "run": [d.isoformat() for d in sorted(days) if days[d] == "run"]}
        off = [f"{d.month}/{d.day}" for d in sorted(days) if days[d] == "off"]
        extra = [f"{d.month}/{d.day}" for d in sorted(days) if days[d] == "extra"]
        print(f"{key}: {min(days)}–{max(days)}｜停駛 {' '.join(off)}" + (f"｜臨時ダイヤ {' '.join(extra)}" if extra else ""))
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    print(f"📄 {OUT}")


if __name__ == "__main__":
    main()
