#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 小田急電鉄 3 線＋箱根登山電車的 topology.json（里程取自日文維基各線「駅一覧」）

箱根登山電車（小田急箱根）的 小田原〜箱根湯本 全是小田急的車在跑，與 箱根湯本〜強羅 分成兩段。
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
# id, 顯示名, 維基條目, 起站, 迄站, [深色, 淺色]
LINES = [
    ("odawara", "小田原線", "小田急小田原線", "新宿", "小田原", ["#5AA9FF", "#1565C0"]),
    ("enoshima", "江ノ島線", "小田急江ノ島線", "相模大野", "片瀬江ノ島", ["#4DD0C4", "#00796B"]),
    ("tama", "多摩線", "小田急多摩線", "新百合ケ丘", "唐木田", ["#B39DFF", "#5E35B1"]),
    ("hakone_yumoto", "箱根登山電車（小田原〜箱根湯本）", "箱根登山鉄道鉄道線", "小田原", "箱根湯本", ["#FF8A65", "#D84315"]),
    ("hakone_gora", "箱根登山電車（箱根湯本〜強羅）", "箱根登山鉄道鉄道線", "箱根湯本", "強羅", ["#FF8A65", "#D84315"]),
]


def main():
    titles = sorted({l[2] for l in LINES})
    with ThreadPoolExecutor(3) as ex:
        soups = dict(zip(titles, ex.map(wiki_topology.get_soup, titles)))
    ids, segments = {}, []
    for seg_id, name, title, start, end, color in LINES:
        run = next(r for r in wiki_topology.station_runs(soups[title]) if {start, end} <= {n for n, _ in r})
        names = [n for n, _ in run]
        part = run[names.index(start):names.index(end) + 1]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"OD_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {[(s['name'], s['km']) for s in sts]}")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Odakyu", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
