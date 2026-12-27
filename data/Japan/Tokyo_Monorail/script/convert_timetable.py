#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 東京モノレール raw_timetable.json＋raw_dates.json → 「車次為中心」格式

- 大部分的車只有各站發車時刻；終點到達＝最後一站發車＋抽查的中位數。
- 普通車在昭和島等快速通過：到達＝前一站發車＋抽查的行駛分鐘（與站頁的時刻最多差 1 分）。
- 行駛日取自逐日掃描；掃描範圍內每天都開的不標。
- 不停的站依拓樸內插成通過站（v=2）。
"""
import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402
from interpolate_passes import PassInterpolator   # noqa: E402
from jp_station_name import clean_station_name   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
HOLIDAYS = ROOT / "data/Japan/holidays_yearend.json"
RENAME = {"浜松町": "モノレール浜松町"}       # 駅探站名 → 拓樸站名
DAY_START = 180                               # 3:00 前始發的車算前一天的深夜
WAIT = "昭和島"                               # 唯一有待避線的站


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def name(raw):
    n = clean_station_name(raw)
    return RENAME.get(n, n)


def running_minutes(records):
    """抽查的列車頁 → {(站, 下一停靠站): 發車到到達的分鐘（中位數）}"""
    runs = defaultdict(list)
    for r in records:
        if "stops" in r:
            s = ekitan.to_stops(r["stops"], DAY_START)
            for x, y in zip(s, s[1:]):
                runs[name(x["sta"]), name(y["sta"])].append(y["arr"] - x["dep"])
    return {k: round(median(v)) for k, v in runs.items()}


def stops_of(r, runs):
    """→ [[站, 到, 發]]"""
    if "stops" in r:
        return [[name(s["sta"]), s["arr"], s["dep"]] for s in ekitan.to_stops(r["stops"], DAY_START)]
    out = [[name(n), d, d] for d, n, _ in r["deps"]]
    for x, y in zip(out, out[1:]):
        if y[0] == WAIT:
            y[1] = min(y[2], x[2] + runs[x[0], WAIT])
    end = name(r["dest"])
    arr = out[-1][2] + runs[out[-1][0], end]
    return out + [[end, arr, arr]]


def main():
    topo = load(JSON_DIR / "topology.json")
    seg = topo["segments"][0]
    ids = {clean_station_name(st["name"]): st["id"] for st in seg["stations"]}
    raw, dated = load(RAW_DIR / "raw_timetable.json"), load(RAW_DIR / "raw_dates.json")
    holidays = set(load(HOLIDAYS))
    dates = dated["dates"]
    pool = {"weekday": [], "holiday": []}
    for i, d in enumerate(dates):
        pool["holiday" if date.fromisoformat(d).weekday() >= 5 or d in holidays else "weekday"].append(i)

    records = {r["tx"]: r for r in [r for rs in raw.values() for r in rs] + dated["extra"]}
    runs = running_minutes(records.values())
    ip = PassInterpolator(topo)
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    for day, idx in pool.items():
        result, special = [], Counter()
        for tx, bits in dated["run"].items():
            on = [dates[i] for i in idx if bits[i] == "1"]
            if not on:
                continue
            r = records[tx]
            stops = stops_of(r, runs)
            train = {"no": tx.split("-")[-1], "type": r["type"] if "type" in r else r["deps"][0][2],
                     "segments": [{"id": seg["id"], "s": [ids[n] for n, _, _ in stops],
                                   "t": [x for _, a, d in stops for x in (a, d)],
                                   "v": [0] + [1] * (len(stops) - 2) + [3]}]}
            kind, ds = ekitan._op(on, [dates[i] for i in idx])
            if kind == "irregular":
                train["operation"], train["dates"] = "irregular", ds
            elif kind == "except":
                train["exclude_dates"] = ds
            if kind != "daily":
                special[kind, tuple(ds)] += 1
            ip.process_train(train)
            result.append(train)
        dup = ekitan.uniquify(result)
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{day}：{len(result)} 班（番号重複 {dup}）{dict(Counter(t['type'] for t in result))}")
        for (kind, ds), n in special.items():
            print("  ", kind, n, "班", ds[:6], "…" if len(ds) > 6 else "")
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:5]}｜無路可通 {list(ip.unreachable)[:5]}")


if __name__ == "__main__":
    main()
