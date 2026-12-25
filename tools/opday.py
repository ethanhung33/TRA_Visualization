#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
opday.py — 日本時刻表「運転日」文字 → 實際行駛日

處理多日期、跨月範圍、條件式與但書，例如：
    １月９・１６日運転
    １２月２７日までの土曜・休日・１月９日～２月２８日の土曜・休日と１２月２９～３１日運転
    土曜・休日運転１２月３１日は運休
    休日と１２月３０日～１月１日は運休・但し、１月２・３日は運転
    ２月２６日まで＜除く、土曜・休日と１２月３０日～１月３日＞運転

用法：
    cal = OpCalendar(date(2027, 1, 1))            # 資料所屬月份（用來推年份）
    run = cal.running("１月９・１６日運転")         # → 行駛日集合；看不懂回傳 None
    cal.fields(run, "weekday")                    # → None（該檔不放）或要寫進列車的欄位

「休日」＝週日＋國定假日（data/Japan/holidays.json），與前端選平日／休日檔的判斷一致。
"""
import re
import json
import unicodedata
from datetime import date, timedelta
from pathlib import Path

HOLIDAYS_JSON = Path(__file__).resolve().parents[1] / "data/Japan/holidays.json"
WD = {"月": 0, "火": 1, "水": 2, "木": 3, "金": 4, "土": 5, "日": 6}
DAYS = "毎日|平日|(?:(?:[月火水木金土日]・)*[月火水木金土日]曜?日?・)?休日|(?:[月火水木金土日]・)*[月火水木金土日]曜日?"
TOKEN = re.compile(
    rf"(?P<until>(?:(?P<um>\d+)月)?(?P<ud>\d+)日まで)"
    rf"|(?P<range>(?:(?P<m1>\d+)月)?(?P<d1>\d+)日?~(?:(?P<m2>\d+)月)?(?P<d2>\d+))"
    rf"|(?P<one>(?:(?P<m>\d+)月)?(?P<d>\d+))"
    rf"|(?P<filter>の(?P<fd>{DAYS}))"
    rf"|(?P<days>{DAYS})"
    rf"|(?P<sep>[日・と]|の)")


class OpCalendar:
    def __init__(self, month, before=45, after=180, off_days=None):
        self.month = month
        self.days = [month + timedelta(days=i) for i in range(-before, after)]
        self.all = set(self.days)
        self.holidays = set(json.load(open(HOLIDAYS_JSON, encoding="utf-8")))
        # 讀休日檔的日子：與該系統 setting.json 的 holiday_calendar 相同（有些公司年末年始跑土休日班表）
        self.off_days = set(json.load(open(off_days, encoding="utf-8"))) if off_days else self.holidays

    def is_off(self, d):
        """前端讀休日檔的日子：週末與國定假日。"""
        return d.weekday() >= 5 or d.isoformat() in self.off_days

    def _date(self, m, d):
        """離資料月份最近的那一年。"""
        cands = []
        for y in (self.month.year - 1, self.month.year, self.month.year + 1):
            try:
                cands.append(date(y, m, d))
            except ValueError:
                pass
        if not cands:
            raise ValueError(f"{m}月{d}日")
        return min(cands, key=lambda x: abs((x - self.month).days))

    def _named(self, spec):
        """「土曜・休日」「木・金曜」「平日」「毎日」→ 行駛日集合。"""
        if spec == "毎日":
            return set(self.all)
        if spec == "平日":
            return {d for d in self.days if not self.is_off(d)}
        out = set()
        if "休日" in spec:
            out |= {d for d in self.days if d.weekday() == 6 or d.isoformat() in self.holidays}
            spec = spec.replace("休日", "")
        wds = {WD[c] for c in re.sub(r"曜日?", "", spec) if c in WD}
        return out | {d for d in self.days if d.weekday() in wds}

    def _set(self, text):
        """日期運算式 → 日期集合。「の土曜・休日」只篩選同一子句、上一個篩選之後的日期。"""
        out = set()
        for clause in re.split(r"と", text):
            pend, mon, pos = set(), None, 0
            while pos < len(clause):
                m = TOKEN.match(clause, pos)
                if not m:
                    raise ValueError(f"{clause[pos:]!r}")
                pos, k = m.end(), m.lastgroup
                g = m.groupdict()
                if g["until"]:
                    mon = int(g["um"] or mon)
                    end = self._date(mon, int(g["ud"]))
                    pend |= {d for d in self.days if d <= end}
                elif g["range"]:
                    mon = int(g["m1"] or mon)
                    a = self._date(mon, int(g["d1"]))
                    mon = int(g["m2"] or mon)
                    b = self._date(mon, int(g["d2"]))
                    if b < a:
                        raise ValueError(f"範圍顛倒 {g['range']}")
                    pend |= {a + timedelta(days=i) for i in range((b - a).days + 1)}
                elif g["one"]:
                    mon = int(g["m"] or mon)
                    pend.add(self._date(mon, int(g["d"])))
                elif g["filter"]:
                    out |= pend & self._named(g["fd"])
                    pend = set()
                elif g["days"]:
                    out |= self._named(g["days"])
            out |= pend
        return out

    def running(self, text):
        """→ 行駛日集合（資料月份前後的期間內）；看不懂回傳 None。"""
        t = re.sub(r"\s", "", unicodedata.normalize("NFKC", text or "")).replace("〜", "~").replace("～", "~")
        t = re.sub(r"但し、「.*$", "", t)          # 「但し、活動中止時可能停駛」之類的說明
        if not t or re.match(r"[^\d]+-[^\d]+間\d", t):     # 只有部分區間停駛：官方頁面已拿掉該區間
            return set(self.all)
        try:
            return self._running(t)
        except (ValueError, TypeError):
            return None

    def _running(self, t):
        t, _, but = t.partition("但し、")
        t = t.rstrip("・")
        m = re.fullmatch(r"(.+?)<除く、(.+)>運転", t)
        if m:
            run = self._set(m[1]) - self._set(m[2])
        elif re.fullmatch(r".+?運転・?.+運休", t):
            base, off = re.fullmatch(r"(.+?)運転・?(.+?)(?:は)?運休", t).groups()
            run = self._set(base) - self._set(off)
        elif t.endswith("運休"):
            run = self.all - self._set(re.sub(r"は?運休$", "", t))
        elif t.endswith("運転"):
            run = self._set(t[:-2])
        else:
            raise ValueError(t)
        if but:
            m = re.fullmatch(r"(.+?)は?(運転|運休)", but)
            if not m:
                raise ValueError(but)
            run = run | self._set(m[1]) if m[2] == "運転" else run - self._set(m[1])
        return run & self.all

    def fields(self, run, day):
        """某班車在 day（weekday／holiday）檔裡要寫的欄位；該檔的日子都不開 → None。

        全開 → {}；期間末仍行駛 → exclude_dates（停駛日）；已結束 → irregular＋dates（行駛日）。
        """
        pool = [d for d in self.days if self.is_off(d) == (day == "holiday")]
        on = [d for d in pool if d in run]
        if not on:
            return None
        if len(on) == len(pool):
            return {}
        if set(pool[-10:]) & run:
            return {"exclude_dates": [d.isoformat() for d in pool if d not in run]}
        return {"operation": "irregular", "dates": [d.isoformat() for d in on]}
