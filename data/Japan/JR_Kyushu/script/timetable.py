#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 九州旅客鉄道 (JR 九州) 在來線時刻表爬蟲（駅探 ekitan.com，共用 tools/ekitan.py）

輸出 json/raw_timetable.json（平日/休日代表日）與 json/raw_dates.json（逐日掃描的實際行駛日）。
站名清單直接取自駅探路線頁，不依賴 topology.json。博多南線屬 JR 西日本，不在此。

用法：
    py data/Japan/JR_Kyushu/script/timetable.py [--dates-only]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

LINES = {
    "28500": "鹿児島本線", "29800": "日豊本線", "29200": "長崎本線", "29600": "久大本線",
    "29700": "豊肥本線", "29000": "肥薩線", "29100": "指宿枕崎線", "30000": "日南線",
    "30100": "宮崎空港線", "30200": "吉都線", "28600": "香椎線", "28700": "篠栗線",
    "28800": "筑肥線", "28900": "三角線", "29300": "唐津線", "29400": "佐世保線",
    "29500": "大村線", "29900": "日田彦山線", "30300": "筑豊本線", "30400": "後藤寺線",
}
KANMON = "7102"          # 山陽本線 岡山〜門司：只要 下関（門司已在鹿児島本線）


class _Every:
    def __contains__(self, _):
        return True


def main():
    lines, names = dict(LINES), {"下関"}
    for lid in LINES:
        names |= {n for n, _ in ekitan.named_direction_links(lid, _Every()) if n}
    sanyo = {n for n, _ in ekitan.named_direction_links(KANMON, _Every())}
    print(f"九州 {len(names)} 站；山陽本線同名站 {sorted(sanyo & names)}")
    lines[KANMON] = "山陽本線 下関"
    if ekitan.FAILS:
        sys.exit(f"❌ 路線頁抓取失敗 {ekitan.FAILS}")
    ekitan.scrape(JSON_DIR, lines, names=names, dates_name="raw_dates.json")


if __name__ == "__main__":
    main()
