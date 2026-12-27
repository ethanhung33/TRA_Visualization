#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json（駅探）→ timetable_weekday/holiday.json

- 派段・跨夜・通過站內插用共用的 tools/ekitan.py。
- 車名：列車番号除以 1000 的餘數就是旅客用號數（9417A → のぞみ417号、2013G → かもめ13号）。
- 行駛日：raw 的 run 是逐日掃描得到的實際行駛日。前端平日讀 weekday 檔、週末與國定假日讀
  holiday 檔，所以依日期種類分成兩份，各自寫成
    全開 → 不標；開超過一半 → exclude_dates（停駛日）；其餘 → irregular + dates（行駛日）。
- 寫檔前逐日重算一次，必須與 run 完全相同。

用法：py data/Japan/Tokkaido_Sanyo_Kyushu_Shinkansen/script/convert_timetable.py
"""
import re
import sys
import json
from datetime import date
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402
from interpolate_passes import PassInterpolator   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def runs_on(item, d):
    """與前端 dayFilter 相同的判斷。"""
    if item.get("operation") == "irregular":
        return d in item["dates"]
    return d not in item.get("exclude_dates", [])


def main():
    topo = load(JSON_DIR / "topology.json")
    raw = load(RAW_DIR / "raw_timetable.json")
    holidays = set(load(ROOT / "data/Japan/holidays.json"))
    seg_name2id = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in topo["segments"]}
    name2id = {n: i for m in seg_name2id.values() for n, i in m.items()}
    name2segs, seg_order = ekitan.build_segment_index(topo)
    ekitan.configure(skip_types=set(), label_fn=lambda t: t["type"])

    is_holiday = {d: date.fromisoformat(d).weekday() >= 5 or d in holidays for d in raw["dates"]}
    result = {}
    for day in ("weekday", "holiday"):
        days = [d for d in raw["dates"] if is_holiday[d] == (day == "holiday")]
        trains = []
        for t in raw["trains"]:
            run = sorted(set(t["run"]) & set(days))
            if not run:
                continue
            off = sorted(set(days) - set(run))
            op = ("daily", []) if not off else ("except", off) if len(off) < len(run) else ("irregular", run)
            number = int(re.match(r"\d+", t["no"]).group()) % 1000
            trains.append({**t, "no": f"{t['type']}{number}号", "key": t["tx"], "op": op})
        report = Counter()
        out = ekitan.convert(trains, topo, name2id, seg_name2id, name2segs, seg_order,
                             PassInterpolator(topo, max_speed_kmh=330), report)
        dropped = {k: v for k, v in report.items() if k.startswith("drop:") or k == "no_segment"}
        if dropped or len(out) != len(trains):
            sys.exit(f"❌ {day} 有列車或車站沒轉換到：{dropped}，{len(trains)} → {len(out)}，不寫檔")
        for d in days:
            want = Counter(t["no"] for t in trains if d in t["run"])
            got = Counter(i["no"].split("|")[0] for i in out if runs_on(i, d))
            if want != got:
                sys.exit(f"❌ {d} 行駛日不一致：{(want - got) + (got - want)}，不寫檔")
        out.sort(key=lambda i: i["segments"][0]["t"][0])
        result[day] = out
        print(f"📄 {day}: {len(out)} 班｜{dict(Counter(i['type'] for i in out))}"
              f"｜指定日行駛 {report['irregular']}、指定日停駛 {report['except']}")

    out_dir = JSON_DIR / "timetable"
    out_dir.mkdir(parents=True, exist_ok=True)
    for day, out in result.items():
        with open(out_dir / f"timetable_{day}.json", "w", encoding="utf-8") as f:
            f.write("[\n" + ",\n".join(json.dumps(i, ensure_ascii=False, separators=(",", ":"))
                                       for i in out) + "\n]\n")


if __name__ == "__main__":
    main()
