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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

# 駅探 lineId → 說明。只掃拓樸內的站（境界外的 関西本線 亀山以西、高山本線 猪谷以北等跳過）
LINES = {
    "5002": "東海道本線 熱海〜米原", "5004": "東海道本線 大垣〜美濃赤坂",
    "3102": "中央本線 塩尻〜名古屋", "6101": "関西本線 名古屋〜亀山",
    "6400": "紀勢本線", "7400": "高山本線", "7700": "飯田線", "7800": "身延線",
    "32500": "御殿場線", "7300": "太多線", "7500": "武豊線", "36300": "名松線",
    "36400": "参宮線",
}

if __name__ == "__main__":
    ekitan.scrape(JSON_DIR, LINES, dates_name="raw_dates.json")
