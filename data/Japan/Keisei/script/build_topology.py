#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 京成電鉄 8 線的 topology.json（里程取自日文維基各線「駅一覧」）

- 成田空港線（成田スカイアクセス）只放京成列車會停的站；京成高砂〜印旛日本医大 與北総線共用軌道，
  其間只有北総停的站（新柴又、矢切…）不屬於京成，不放。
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
    ("main", "本線", "京成本線", "京成上野", "成田空港", ["#4F8FE8", "#1359A8"]),
    ("oshiage", "押上線", "京成押上線", "押上", "青砥", ["#5EC4F0", "#0A87BE"]),
    ("kanamachi", "金町線", "京成金町線", "京成高砂", "京成金町", ["#9CCC65", "#558B2F"]),
    ("chiba", "千葉線", "京成千葉線", "京成津田沼", "千葉中央", ["#FFB74D", "#EF6C00"]),
    ("chihara", "千原線", "京成千原線", "千葉中央", "ちはら台", ["#F48FB1", "#C2185B"]),
    ("matsudo", "松戸線", "京成松戸線", "松戸", "京成津田沼", ["#CE93D8", "#8E24AA"]),
    ("higashi_narita", "東成田線", "京成東成田線", "京成成田", "東成田", ["#B0BEC5", "#607D8B"]),
    ("skyaccess", "成田空港線（成田スカイアクセス）", "京成成田空港線", "京成高砂", "成田空港", ["#FF9E40", "#E65100"]),
]


def main():
    with ThreadPoolExecutor(3) as ex:
        soups = list(ex.map(lambda l: wiki_topology.get_soup(l[2]), LINES))
    ids, segments = {}, []
    for (seg_id, name, _, start, end, color), soup in zip(LINES, soups):
        for run in wiki_topology.station_runs(soup):
            names = [n for n, _ in run]
            if start in names and end in names:
                break
        else:
            sys.exit(f"❌ {name}：找不到含 {start}、{end} 的車站表")
        part = [x for x in run[names.index(start):names.index(end) + 1] if "接続点" not in x[0]]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"KS_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {start}–{end} {sts[-1]['km']}km")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Keisei", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
