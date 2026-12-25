#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
operating_days.py — 南海只在部分日子行駛的列車 → dates / exclude_dates

依官方時刻表頁（kensaku.nankai.co.jp 的 T5）與 こうや・りんかん 時刻表的註記：
- GRAN天空：每週三與第 2・4 個週四停駛；週三是假日則改停隔天；第 2・4 個週四是假日則照開。
- 平日 10:30、14:31、14:40 的高野山電車（配合 GRAN天空）：停駛日相同。
- 冬季運休（こP・各C）：12/1–12/29、1/4–2 月底停駛。冬季運轉（りP・りQ）：只在這段期間行駛。

timetable.py 寫檔前會呼叫。單獨執行則就地更新現有的時刻表（不重爬），也用來把日期往後延伸：
    py data/Japan/Nankai/script/operating_days.py
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from opday import OpCalendar, HOLIDAYS_JSON   # noqa: E402

TIMETABLE = Path(__file__).parent.parent / "json" / "timetable"
YEAREND = HOLIDAYS_JSON.with_name("holidays_yearend.json")      # 12/30–1/3 跑土休日班表
AHEAD = 365
CABLE_WITH_TENKU = {630, 871, 880}                              # 10:30、14:31、14:40
WINTER_OFF, WINTER_ON = " (冬季運休)", " (冬季運轉)"
OLD_LABELS = {"特急こうや (冬季部分運休)": "特急こうや (冬季運休)", "各停 (冬季部分運休)": "各駅停車 (冬季運休)",
              "特急りんかん (冬季部分運休)": "特急りんかん (冬季運轉)", "特急りんかん (冬季部分行駛)": "特急りんかん (冬季運轉)"}


def tenku_runs(d, holidays):
    prev = d - timedelta(days=1)
    if prev.weekday() == 2 and prev.isoformat() in holidays:
        return False
    if d.weekday() == 2:
        return d.isoformat() in holidays
    if d.weekday() == 3 and (d.day - 1) // 7 in (1, 3):
        return d.isoformat() in holidays
    return True


def is_winter(d):
    return (d.month == 12 and d.day <= 29) or (d.month == 1 and d.day >= 4) or d.month == 2


def apply_operating_days(trains, day):
    cal = OpCalendar(date.today().replace(day=1), before=0, after=AHEAD, off_days=YEAREND)
    pool = [d for d in cal.days if cal.is_off(d) == (day == "holiday")]
    tenku_off = [d.isoformat() for d in pool if not tenku_runs(d, cal.holidays)]
    winter = [d.isoformat() for d in pool if is_winter(d)]
    count = {}
    for t in trains:
        kind = OLD_LABELS.get(t["type"], t["type"])
        seg = t["segments"][0]
        rule = None
        if kind == "GRAN天空" or (day == "weekday" and seg["id"] == "koyayama_ropeway"
                                  and seg["t"][1] in CABLE_WITH_TENKU):
            rule = "tenku"
        elif kind.endswith(WINTER_OFF):
            kind, rule = kind.removesuffix(WINTER_OFF), "winter_off"
        elif kind.endswith(WINTER_ON):
            kind, rule = kind.removesuffix(WINTER_ON), "winter_on"
        rule = rule or t.get("day_rule")
        if not rule:
            continue
        t["type"], t["day_rule"] = kind, rule            # 記下規則，之後單獨執行時才認得
        t.pop("dates", None)
        if rule == "winter_on":
            t["operation"], t["dates"] = "irregular", winter
        else:
            t["exclude_dates"] = tenku_off if rule == "tenku" else winter
        count[rule] = count.get(rule, 0) + 1
    print(f"📅 {day}: {count}")


def main():
    for day in ("weekday", "holiday"):
        path = TIMETABLE / f"timetable_{day}.json"
        trains = json.load(open(path, encoding="utf-8"))
        apply_operating_days(trains, day)
        with open(path, "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join("  " + json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in trains) + "\n]\n")


if __name__ == "__main__":
    main()
