#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""raw/raw_official.json → timetable_weekday.json、timetable_holiday.json

同一班車在某幾天時刻不同時拆成好幾筆，主鍵為「車次|mmdd」（前端只顯示 | 之前）。
"""
import json
import re
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
JAPAN = BASE.parent
sys.path.insert(0, str(JAPAN.parents[1] / "tools"))
from interpolate_passes import PassInterpolator  # noqa: E402

RAW = json.loads((BASE / "raw/raw_official.json").read_text(encoding="utf-8"))
TOPO = json.loads((BASE / "json/topology.json").read_text(encoding="utf-8"))
HOLIDAYS = set(json.loads((JAPAN / "holidays.json").read_text(encoding="utf-8")))
STATION = {st["name"]: st["id"] for seg in TOPO["segments"] for st in seg["stations"]}
LINE = {seg["id"]: {st["id"] for st in seg["stations"]} for seg in TOPO["segments"]}

FROM = "2026-12-01"      # 更早的運轉日不收：那時的時刻表可能不同
CLOSED = [f"2027-02-{d}" for d in range(15, 20)]
# 2026-12-29～31 パーシー號檢修，由トーマス號照原時刻代開 https://thomas.daitetsu.jp/339016
REPLACED = {d: ("きかんしゃパーシー", "きかんしゃトーマス") for d in ("2026-12-29", "2026-12-30", "2026-12-31")}


def minutes(text):
    m = re.search(r"(\d{1,2}):(\d\d)", text)
    return int(m[1]) * 60 + int(m[2]) if m else None


def is_holiday(d):
    return d in HOLIDAYS or date.fromisoformat(d).weekday() >= 5


def train(no, typ, rows, **extra):
    """rows：[(站名, 着/発/空白, 文字)]；同一站的着、発合成一站，沒有時刻的列略過（通過站由內插補上）"""
    stops = []
    for name, ad, text in rows:
        t, sid = minutes(text), STATION[name]
        if t is None:
            continue
        if stops and stops[-1][0] == sid:
            stops[-1][2] = t
        else:
            stops.append([sid, t, t])
    times = [x for s in stops for x in s[1:]]
    if len(stops) < 2 or times != sorted(times):
        raise ValueError(f"{no} 時刻有誤：{stops}")
    ids = [s[0] for s in stops]
    seg = next(k for k, v in LINE.items() if v >= set(ids))
    return {"no": no, "type": typ, **extra, "segments": [
        {"id": seg, "s": ids, "t": times, "v": [0] + [1] * (len(ids) - 2) + [3]}]}


def type_of(col):
    if col["kind"] == "普通":
        return "普通"
    if col["name"].startswith("EL"):
        return "EL急行"
    return re.match(r"きかんしゃ(トーマス|パーシー)", col["name"])[0]


def main_line():
    out = []
    for col in [c for table in RAW["main"] for c in table]:
        typ = type_of(col)
        if col["op"] == "daily":
            out.append(train(col["no"], typ, col["rows"], exclude_dates=list(CLOSED)))
            continue
        by_type = {}
        for d in RAW["days"][col["op"]]:
            if d >= FROM:
                a, b = REPLACED.get(d, (None, None))
                by_type.setdefault(b if typ == a else typ, []).append(d)
        for t, dates in by_type.items():
            out.append(train(col["no"], t, col["rows"], operation="irregular", dates=dates))
    return out


def change_0313(trains):
    """4004M 改時刻：官網的時刻表換成新時刻之後，這段就不再適用"""
    table = RAW["change0313"][1:]
    old = next(t for t in trains if t["no"] == "4004M")
    first = minutes(table[0][1])
    if old["segments"][0]["t"][0] != first:
        print("⚠️ 4004M 已不是改點前的時刻，略過 3/13 的變更（請確認後刪掉 change_0313）")
        return
    rows = [(re.sub(r"\(着\)", "", r[0]), "", r[2]) for r in table]
    if len(rows) != 12:
        raise ValueError("3/13 變更的表格站數不對")
    old["valid_until"] = "2027-03-12"
    trains.append(train("4004M|0313", "普通", rows, valid_from="2027-03-13"))


def closure():
    """2/15～19 伐木：合格～川根温泉笹間渡 由巴士代行，只收電車的部分"""
    out = []
    for table, dates in zip(RAW["closure0215"], (CLOSED[:4], CLOSED[:4], CLOSED[4:], CLOSED[4:])):
        body = [(re.match(r"[^※（]+", r[0])[0], r[1], r[2:]) for r in table[2:]]
        cut = next(i for i, r in enumerate(body) if r[0] == "合格" and r[1] == "着")
        for c, vehicle in enumerate(table[1][2:]):
            if "電車" not in vehicle:
                continue
            rows = [(n, ad, texts[c]) for n, ad, texts in body]
            if "↓" in vehicle:
                rows = rows[:cut + 1] if vehicle.startswith("電車") else rows[cut + 1:]
            no = re.search(r"電車変?(\d+M)", vehicle)[1]
            out.append(train(f"{no}|{dates[0][5:].replace('-', '')}", "普通", rows, operation="irregular", dates=list(dates)))
    return out


def extra_0110(trains):
    """1/10 臨時電車「直行」：金谷、新金谷、門出 停車。取代當天同時刻的普通車（金谷～新金谷 的區間車）"""
    day, out, taken = "2027-01-10", [], set()
    for table, word in zip(RAW["extra0110"], ("下り", "上り")):
        n = 0
        for row in table[1:]:
            if not row[0].startswith("直行"):
                continue
            n += 1
            mid = re.split("／", row[2])
            names = ("金谷", "新金谷", "新金谷", "門出") if word == "下り" else ("門出", "新金谷", "新金谷", "金谷")
            t = train(f"直行 {word}{n}", "直行", list(zip(names, [""] * 4, (row[1], *mid, row[3]))), operation="irregular", dates=[day])
            out.append(t)
            taken.add((word, t["segments"][0]["t"][0 if word == "下り" else -1]))
    kanaya = STATION["金谷"]
    for t in trains:
        seg = t["segments"][0]
        if (seg["s"][0] == kanaya and ("下り", seg["t"][0]) in taken) or (seg["s"][-1] == kanaya and ("上り", seg["t"][-1]) in taken):
            if t.get("operation") == "irregular":
                if day not in t["dates"]:
                    continue
                t["dates"] = [d for d in t["dates"] if d != day]
            else:
                t["exclude_dates"].append(day)
            print(f"   1/10 由「直行」取代：{t['no']}")
    return out


def ikawa_line():
    out = []
    for table in RAW["abt"]:
        for c, no in enumerate(table[0][1:], 1):
            out.append(train(no, "トロッコ列車", [(r[0], "", r[c]) for r in table[3:]]))
    # 星空列車：只公布 千頭、奥大井湖上 的時刻；要來回一起買，不能單程搭。https://daitetsu.jp/stargazingtrain2026
    d, dates = date(2026, 12, 1), []
    while d <= date(2027, 2, 28):
        s = d.isoformat()
        if is_holiday(s) and s not in ("2027-01-01", "2027-01-02", "2027-01-03"):
            dates.append(s)
        d += timedelta(days=1)
    for no, rows in (("星空列車 往路", [("千頭", "", "17:25"), ("奥大井湖上", "", "18:30")]),
                     ("星空列車 復路", [("奥大井湖上", "", "19:24"), ("千頭", "", "20:24")])):
        out.append(train(no, "星空列車", rows, tour_only=True, operation="irregular", dates=list(dates)))
    return out


def main():
    trains = main_line()
    change_0313(trains)
    trains += extra_0110(trains)
    trains += closure() + ikawa_line()
    ip = PassInterpolator(TOPO)
    for t in trains:
        ip.process_train(t)
    if ip.unreachable or ip.implausible:
        raise ValueError(f"找不到路：{dict(ip.unreachable)} {dict(ip.implausible)}")
    (BASE / "json/timetable").mkdir(exist_ok=True)
    for kind in ("weekday", "holiday"):
        data = []
        for t in trains:
            if t.get("operation") == "irregular":
                dates = [d for d in t["dates"] if is_holiday(d) == (kind == "holiday")]
                if dates:
                    data.append({**t, "dates": dates})
            else:
                off = [d for d in t.get("exclude_dates", []) if is_holiday(d) == (kind == "holiday")]
                data.append({**{k: v for k, v in t.items() if k != "exclude_dates"}, **({"exclude_dates": off} if off else {})})
        # 同一天不能有同號的車；同號但日期不同的（パーシー 由 トーマス 代開）加上日期區別
        for no, n in Counter(t["no"] for t in data).items():
            if n > 1:
                for t in [t for t in data if t["no"] == no][1:]:
                    t["no"] = f"{no}|{t['dates'][0][5:].replace('-', '')}"
        if len({t["no"] for t in data}) != len(data):
            raise ValueError("主鍵重複")
        (BASE / f"json/timetable/timetable_{kind}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"✅ timetable_{kind}.json {len(data)} 班", dict(Counter(t["type"] for t in data)))


if __name__ == "__main__":
    main()
