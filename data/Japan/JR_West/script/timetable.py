#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — JR 西日本在來線時刻表爬蟲（駅探 ekitan.com，共用 tools/ekitan.py）

輸出 json/raw_timetable.json與 raw_extra.json（門司–小倉、井原鉄道），平日/休日各一個代表日。
轉換見 convert_timetable.py。

用法：
    py data/Japan/JR_West/script/timetable.py [--extra-only] [--dates-only]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

# 駅探 lineId → 說明。只掃拓樸內的站，他社區間（亀山以東、猪谷以南等）自動跳過
LINES = {
    "37300": "北陸本線", "90300": "琵琶湖線", "5003": "東海道本線 米原〜神戸",
    "90400": "JR京都線", "90500": "JR神戸線", "7100": "山陽本線", "6500": "湖西線",
    "7900": "草津線", "6600": "奈良線", "90200": "嵯峨野線", "7000": "山陰本線",
    "38200": "舞鶴線", "38500": "小浜線", "5800": "福知山線", "90600": "JR宝塚線",
    "7200": "大阪環状線", "6900": "桜島線", "90800": "JRゆめ咲線", "56500": "おおさか東線",
    "6000": "JR東西線", "6300": "片町線", "90100": "学研都市線", "6101": "関西本線 名古屋〜大阪",
    "6102": "関西本線 今宮〜JR難波", "90700": "大和路線", "5900": "阪和線", "6200": "関西空港線",
    "6700": "桜井線", "6800": "和歌山線", "6400": "紀勢本線", "90000": "きのくに線",
    "37700": "加古川線", "36600": "播但線", "37900": "姫新線", "36500": "赤穂線",
    "39000": "津山線", "37800": "吉備線", "39200": "宇野線", "40800": "本四備讃線",
    "37100": "伯備線", "37400": "因美線", "38700": "境線", "38000": "木次線",
    "37000": "芸備線", "36800": "福塩線", "38100": "呉線", "37600": "可部線",
    "36900": "岩徳線", "39300": "山口線", "39100": "宇部線", "38600": "小野田線",
    "38300": "美祢線", "36700": "越美北線", "7400": "高山本線", "38400": "七尾線",
    "37500": "城端線", "37200": "氷見線", "44600": "大糸線", "30500": "博多南線",
}

# 他社列車跑在拓樸內的短區間：門司–小倉（JR 九州）、清音–総社・神辺–福山（井原鉄道）
EXTRA_LINES = {"28500": "鹿児島本線 門司・小倉", "44500": "井原鉄道"}
EXTRA_NAMES = {"門司", "小倉", "清音", "総社", "神辺", "福山"}

if __name__ == "__main__":
    flags = {f for f in ("--extra-only", "--dates-only") if f in sys.argv}
    argv = [a for a in sys.argv[1:] if a not in flags]
    if "--dates-only" in flags:
        argv.append("--dates-only")
    if "--extra-only" not in flags:
        ekitan.scrape(JSON_DIR, LINES, argv=argv, dates_name="raw_dates.json")
    ekitan.scrape(JSON_DIR, EXTRA_LINES, argv=argv, names=EXTRA_NAMES,
                  out_name="raw_extra.json", dates_name="raw_extra_dates.json")
