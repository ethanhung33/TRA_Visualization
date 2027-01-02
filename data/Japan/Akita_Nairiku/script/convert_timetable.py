#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
raw_timetable.json＋raw_dates.json → timetable_weekday/holiday.json（tools/ekitan.py）

週末的 急行もりよし 由觀光車輛擔當，哪天是哪一輛手寫在 tourist_cars.json：那些日子拆成另一筆，
主鍵為「車次|代號」（前端只顯示 | 之前），車種名稱加上車輛名稱。
"""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

BASE = Path(__file__).resolve().parent.parent
EXPRESS = "急行もりよし"


def split_cars():
    spec = json.loads((BASE / "script/tourist_cars.json").read_text(encoding="utf-8"))
    holidays = set(json.loads((BASE.parent / "holidays.json").read_text(encoding="utf-8")))
    every = [d for c in spec["cars"] for d in c["dates"]]
    if len(every) != len(set(every)):
        sys.exit("❌ tourist_cars.json 同一天寫了兩輛車")
    for kind in ("weekday", "holiday"):
        path = BASE / f"json/timetable/timetable_{kind}.json"
        out = []
        for t in json.loads(path.read_text(encoding="utf-8")):
            if "もりよし" not in t["type"]:      # 駅探標成「特急もりよし」，官方是急行
                out.append(t)
                continue
            t["type"] = EXPRESS
            cars = []
            for c in spec["cars"]:
                days = [d for d in c["dates"] if (date.fromisoformat(d).weekday() >= 5 or d in holidays) == (kind == "holiday")
                        and ("dates" not in t or d in t["dates"]) and d not in t.get("exclude_dates", [])]
                if days:
                    cars.append({**{k: v for k, v in t.items() if k != "exclude_dates"}, "no": f"{t['no']}|{c['key']}",
                                 "type": f"{EXPRESS} {c['name']}", "operation": "irregular", "dates": days})
            taken = {d for c in cars for d in c["dates"]}
            if "dates" in t:
                t["dates"] = [d for d in t["dates"] if d not in taken]
            elif taken:
                t["exclude_dates"] = sorted({*t.get("exclude_dates", []), *taken})
            out += cars if t.get("dates") == [] else [t, *cars]
        if sum(t["type"] == EXPRESS for t in out) != 3:
            sys.exit("❌ 急行もりよし 應該有 3 班，駅探的種別名稱可能變了")
        path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"🚃 {kind}：", [(t["no"], t["type"], len(t.get("dates", []))) for t in out if t["type"].startswith(EXPRESS)])


if __name__ == "__main__":
    ekitan.configure()
    ekitan.convert_system(BASE / "json")
    split_cars()
