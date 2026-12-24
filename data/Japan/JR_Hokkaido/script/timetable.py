#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 北海道旅客鉄道 (JR 北海道) 在來線時刻表爬蟲（駅探 ekitan.com，共用 tools/ekitan.py）

輸出 json/raw_timetable.json（平日/休日代表日）與 json/raw_dates.json（逐日掃描的實際行駛日）。
站名清單直接取自駅探路線頁，不依賴 topology.json。北海道新幹線另有系統，不在此。

用法：
    py data/Japan/JR_Hokkaido/script/timetable.py [--dates-only]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

LINES = {
    "39600": "函館本線", "39400": "千歳線", "40300": "石勝線", "39800": "室蘭本線", "39700": "日高本線",
    "39900": "根室本線", "39500": "富良野線", "91000": "学園都市線", "40500": "宗谷本線",
    "40200": "石北本線", "40400": "釧網本線",
}
ISARIBI = "40600"        # 道南いさりび鉄道：只掃與 JR 共用的 函館・五稜郭（列車駛入 JR 區間）


class _Every:
    def __contains__(self, _):
        return True


def main():
    lines, names = dict(LINES), set()
    for lid in LINES:
        names |= {n for n, _ in ekitan.named_direction_links(lid, _Every()) if n}
    if ekitan.FAILS:
        sys.exit(f"❌ 路線頁抓取失敗 {ekitan.FAILS}")
    print(f"JR 北海道 {len(names)} 站")
    lines[ISARIBI] = "道南いさりび鉄道 函館・五稜郭"
    ekitan.scrape(JSON_DIR, lines, names=names, dates_name="raw_dates.json")


if __name__ == "__main__":
    main()
