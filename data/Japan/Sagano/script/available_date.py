#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
available_date.py — 嵯峨野観光鉄道の営業日リスト生成（今日から約 13 ヶ月分）

- 発表済みの季：raw_timetable.json の定期列車の運転日
  「3月1日〜12月29日運転・3月4・11・18日・…運休」をそのまま使う（行楽期の水曜運行も正確）。
- 未発表の季：毎週水曜運休＋冬季（12/30〜2 月末）全休と仮定した推定。
"""
import re
import sys
import json
import datetime
import unicodedata
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
WEDNESDAY = 2


def published_season(today):
    """→ (開始日, 終了日, 運休日の集合)。読めなければ None。"""
    with open(RAW_DIR / "raw_timetable.json", encoding="utf-8") as f:
        raw = json.load(f)
    text = next((t["opday"] for t in raw["weekday"] if "運休" in t["opday"]), "")
    text = unicodedata.normalize("NFKC", text)
    m = re.match(r"(\d+)月(\d+)日[~〜](\d+)月(\d+)日運転・(.+)運休$", text)
    if not m:
        return None
    m1, d1, m2, d2 = map(int, m.groups()[:4])
    # 年は書かれていない → 運休日がすべて水曜になる年を採用
    for year in (today.year, today.year + 1, today.year - 1):
        off, mon = set(), None
        for a, b in re.findall(r"(\d+)月|(\d+)", m.group(5)):
            if a:
                mon = int(a)
            else:
                off.add(datetime.date(year, mon, int(b)))
        if all(d.weekday() == WEDNESDAY for d in off):
            return datetime.date(year, m1, d1), datetime.date(year, m2, d2), off
    return None


def main():
    today = datetime.date.today()
    season = published_season(today)
    if season:
        print(f"📅 発表済み：{season[0]} 〜 {season[1]}（運休 {len(season[2])} 日）")
    else:
        print("⚠️ 運転日の文字を解釈できないため、全期間を推定で作成")

    dates = []
    for i in range(401):
        d = today + datetime.timedelta(days=i)
        if season and season[0] <= d <= season[1]:
            ok = d not in season[2]
        else:
            winter = d.month in (1, 2) or (d.month == 12 and d.day >= 30)
            ok = not winter and d.weekday() != WEDNESDAY
        if ok:
            dates.append(d.isoformat())

    with open(JSON_DIR / "available_dates.json", "w", encoding="utf-8") as f:
        json.dump(dates, f, ensure_ascii=False, indent=0)
    print(f"🎉 available_dates.json：{len(dates)} 営業日（{dates[0]} 〜 {dates[-1]}）")


if __name__ == "__main__":
    main()
