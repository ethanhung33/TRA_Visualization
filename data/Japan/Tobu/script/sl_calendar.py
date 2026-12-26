#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sl_calendar.py — SL大樹 官網的運転日カレンダー → json/sl_calendar.json（只抓一頁）

駅探只有平日／休日各一個代表日，SL 會變成每天都開；官網逐日標了運行模式（A〜G），每種模式開哪幾號寫在 convert_timetable.py 的 PATTERNS。
官網只公布約三個月，過期後重跑這支再重轉即可（舊的日期會保留）。H＝特別運行，班次另外公告，不收錄。
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import polite   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

URL = "https://www.tobu.co.jp/sl/guide/"
OUT = Path(__file__).parent.parent / "json/sl_calendar.json"


def main():
    r = polite.get(URL, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    soup = BeautifulSoup(r.content.decode("utf-8"), "html.parser")
    days = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for box in soup.select(".tarin-calender-content"):
        year, month = int(box.select_one(".yeah").get_text()), int(box.select_one(".month-num").get_text())
        for td in box.select("table.train-calendar td"):
            n = td.select_one(".day-number")
            m = re.search(r"運行パターン([A-Z])", td.get_text())
            if n and m:
                days[date(year, month, int(n.get_text())).isoformat()] = m[1]
    if len(days) < 28:
        sys.exit("❌ 日曆解析不到，頁面可能改版，不寫檔")
    OUT.write_text(json.dumps(dict(sorted(days.items())), ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"✅ {len(days)} 天：{min(days)}〜{max(days)}")


if __name__ == "__main__":
    main()
