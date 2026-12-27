#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
subway.py — 從地下鐵開進近鐵的列車在地下鐵區間的時刻（駅探各站頁）→ raw/raw_subway.json

近鐵官網的車次頁只從境界站（長田、竹田）列起，開進來的車看不到地下鐵那一段。
大阪メトロ中央線、京都市営地下鉄烏丸線各掃一遍站頁（約 60 次請求、一分鐘），以列車 id 串出整班車的發車時刻，
只留行先在地下鐵之外的車。境界站的發車在駅探歸近鐵的線，所以末筆是境界站的前一站。改點後與 timetable.py 一起重跑。

raw_subway.json：{"weekday": [{"line": 線名, "dest": 行先, "deps": [[分, 站名], ...]}, ...]}（末筆＝高井田／くいな橋）
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402

ekitan.INTERVAL = 1.0
ekitan.COOLDOWNS = ()        # 被擋就停
JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
LINES = {"22700": ("中央線", "高井田", {"夢洲", "コスモスクエア", "大阪港", "朝潮橋", "弁天町", "九条", "阿波座", "本町", "堺筋本町",
                                 "谷町四丁目", "森ノ宮", "緑橋", "深江橋", "高井田", "長田"}),
         "17700": ("烏丸線", "くいな橋", {"国際会館", "松ケ崎", "北山", "北大路", "鞍馬口", "今出川", "丸太町", "烏丸御池", "四条", "五条",
                                 "京都", "九条", "十条", "くいな橋", "竹田"})}


def main():
    pages = ekitan.PageCache(RAW_DIR / "raw_subway.json.partial.jsonl")
    out = {day: [] for day in ekitan.DAYS}
    for lid, (line, last, names) in LINES.items():
        for day, trains in ekitan.collect_lines(pages, {lid: line}, names).items():
            for t in trains.values():
                deps = [[m, n] for m, n, _ in t["deps"]]
                if len(deps) > 1 and deps[-1][1] == last and t["dest"] not in names:
                    out[day].append({"line": line, "dest": t["dest"], "deps": deps})
    print(Counter((t["line"], t["dest"]) for ts in out.values() for t in ts))
    if ekitan.FAILS or not all(out.values()):
        sys.exit(f"❌ 失敗，不寫檔；重跑只補抓：{ekitan.FAILS}")
    (RAW_DIR / "raw_subway.json").write_text(
        "{" + ",\n".join(f'"{d}":[\n' + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in ts) + "]"
                         for d, ts in out.items()) + "}", encoding="utf-8")
    pages.done()
    print({d: len(ts) for d, ts in out.items()})


if __name__ == "__main__":
    main()
