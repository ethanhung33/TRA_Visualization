#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 西武鉄道 12 線的 topology.json（里程取自日文維基各線「駅一覧」）
"""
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
# id, 顯示名, 維基條目, 起站, 迄站, 不屬於這段的站, [深色, 淺色]
LINES = [
    ("ikebukuro", "池袋線", "西武池袋線", "池袋", "吾野", set(), ["#FFA040", "#D65A00"]),
    ("chichibu", "西武秩父線", "西武秩父線", "吾野", "西武秩父", set(), ["#FFA040", "#D65A00"]),
    ("yurakucho", "西武有楽町線", "西武有楽町線", "小竹向原", "練馬", set(), ["#FFA040", "#D65A00"]),
    ("toshima", "豊島線", "西武豊島線", "練馬", "豊島園", set(), ["#FFA040", "#D65A00"]),
    ("sayama", "狭山線", "西武狭山線", "西所沢", "西武球場前", set(), ["#FFA040", "#D65A00"]),
    ("yamaguchi", "山口線（レオライナー）", "西武山口線", "多摩湖", "西武球場前", set(), ["#FF6E7A", "#C81E32"]),
    ("shinjuku", "新宿線", "西武新宿線", "西武新宿", "本川越", set(), ["#4FB3F0", "#0077B8"]),
    ("haijima", "拝島線", "西武拝島線", "小平", "拝島", set(), ["#4FB3F0", "#0077B8"]),
    ("tamako", "多摩湖線", "西武多摩湖線", "国分寺", "多摩湖", set(), ["#F2C14E", "#A87400"]),
    ("kokubunji", "国分寺線", "西武国分寺線", "国分寺", "東村山", set(), ["#5CC98A", "#1E8449"]),
    ("seibuen", "西武園線", "西武園線", "東村山", "西武園", set(), ["#5CC98A", "#1E8449"]),
    ("tamagawa", "多摩川線", "西武多摩川線", "武蔵境", "是政", set(), ["#FFB27A", "#B85C1E"]),
]


def chain(runs):
    """首尾相接的車站表（途中換里程基準而拆成幾張）接成一條；其餘原樣"""
    out = []
    for r in runs:
        if out and out[-1][-1] == r[0]:
            out[-1] = out[-1] + r[1:]
        else:
            out.append(list(r))
    return out


def main():
    titles = sorted({l[2] for l in LINES})
    with ThreadPoolExecutor(3) as ex:
        soups = dict(zip(titles, ex.map(wiki_topology.get_soup, titles)))
    ids, segments = {}, []
    for seg_id, name, title, start, end, skip, color in LINES:
        run = next(r for r in chain(wiki_topology.station_runs(soups[title])) if {start, end} <= {n for n, _ in r})
        names = [n for n, _ in run]
        part = [x for x in run[names.index(start):names.index(end) + 1] if x[0] not in skip]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"SB_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {[(s['name'], s['km']) for s in sts]}")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Seibu", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
