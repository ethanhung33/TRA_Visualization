#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_topology.py — 西日本鉄道 4 線的 topology.json（里程取自日文維基各線「駅一覧」）"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
# id, 顯示名, 維基條目, 起站, 迄站
LINES = [
    ("omuta", "天神大牟田線", "西鉄天神大牟田線", "西鉄福岡", "大牟田"),
    ("dazaifu", "太宰府線", "西鉄太宰府線", "西鉄二日市", "太宰府"),
    ("amagi", "甘木線", "西鉄甘木線", "宮の陣", "甘木"),
    ("kaizuka", "貝塚線", "西鉄貝塚線", "貝塚", "西鉄新宮"),
]


def main():
    with ThreadPoolExecutor(2) as ex:
        soups = list(ex.map(lambda l: wiki_topology.get_soup(l[2]), LINES))
    ids, segments = {}, []
    for (seg_id, name, _, start, end), soup in zip(LINES, soups):
        runs = wiki_topology.station_runs(soup)
        run = next((r for r in runs if {start, end} <= {n for n, _ in r}), None)
        if not run:
            sys.exit(f"❌ {name}：找不到含 {start}、{end} 的車站表 {[(r[0], r[-1], len(r)) for r in runs]}")
        names = [n for n, _ in run]
        if names.index(start) > names.index(end):        # 甘木線的表從甘木排起
            run = [(n, run[-1][1] - km) for n, km in reversed(run)]
            names.reverse()
        part = run[names.index(start):names.index(end) + 1]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"NNR_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {[(s['name'], s['km']) for s in sts]}")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Nishitetsu", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
