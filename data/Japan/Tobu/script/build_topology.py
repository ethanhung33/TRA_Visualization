#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 東武鉄道 12 線的 topology.json（里程取自日文維基各線「駅一覧」）

- 伊勢崎線在 東武動物公園 分成 スカイツリーライン 與 伊勢崎線 兩段；押上〜曳舟 是另一段（維基併在同一張表）。
- 小泉線的 東小泉〜太田 是另一段。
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
    ("skytree", "東武スカイツリーライン", "東武伊勢崎線", "浅草", "東武動物公園", {"押上"}, ["#64B5F6", "#1565C0"]),
    ("oshiage", "東武スカイツリーライン（押上〜曳舟）", "東武伊勢崎線", "押上", "曳舟", set(), ["#64B5F6", "#1565C0"]),
    ("isesaki", "伊勢崎線", "東武伊勢崎線", "東武動物公園", "伊勢崎", set(), ["#FF8A80", "#C62828"]),
    ("nikko", "日光線", "東武日光線", "東武動物公園", "東武日光", set(), ["#FFB74D", "#E65100"]),
    ("kinugawa", "鬼怒川線", "東武鬼怒川線", "下今市", "新藤原", set(), ["#FFD180", "#BF6D00"]),
    ("utsunomiya", "宇都宮線", "東武宇都宮線", "新栃木", "東武宇都宮", set(), ["#FFCC80", "#A65B00"]),
    ("kameido", "亀戸線", "東武亀戸線", "曳舟", "亀戸", set(), ["#90CAF9", "#1976D2"]),
    ("daishi", "大師線", "東武大師線", "西新井", "大師前", set(), ["#90CAF9", "#1976D2"]),
    ("sano", "佐野線", "東武佐野線", "館林", "葛生", set(), ["#EF9A9A", "#D32F2F"]),
    ("koizumi", "小泉線", "東武小泉線", "館林", "西小泉", set(), ["#F48FB1", "#AD1457"]),
    ("koizumi_ota", "小泉線（東小泉〜太田）", "東武小泉線", "東小泉", "太田", set(), ["#F48FB1", "#AD1457"]),
    ("kiryu", "桐生線", "東武桐生線", "太田", "赤城", set(), ["#CE93D8", "#7B1FA2"]),
    ("noda", "野田線（アーバンパークライン）", "東武野田線", "大宮", "船橋", set(), ["#4DD0E1", "#00838F"]),
    ("tojo", "東上線", "東武東上本線", "池袋", "寄居", set(), ["#7986CB", "#283593"]),
    ("ogose", "越生線", "東武越生線", "坂戸", "越生", set(), ["#AED581", "#558B2F"]),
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
            ids.setdefault(n, f"TB_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {[(s['name'], s['km']) for s in sts]}")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Tobu", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
