#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 京王電鉄 7 線的 topology.json（里程取自日文維基各線「駅一覧」）

- 京王線新宿 與 新線新宿 是同一站的不同月台 → 共用一個站「新宿」（與都営新宿線、JR 同名，跨公司才接得起來）。
  京王線不經過 初台、幡ヶ谷，這兩站只放在京王新線。
- 京王線在 新宿〜笹塚 與京王新線平行 → 獨立成一段，京王新線的視圖才不會混進京王線的車（strict_segments 以段區分）。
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
    ("keio_shinjuku", "京王線（新宿〜笹塚）", "京王線", "新宿", "笹塚", ["#F06BA8", "#C2185B"]),
    ("keio", "京王線", "京王線", "笹塚", "京王八王子", ["#F06BA8", "#C2185B"]),
    ("shinsen", "京王新線", "京王新線", "新宿", "笹塚", ["#F8A5CB", "#D81B60"]),
    ("sagamihara", "相模原線", "京王相模原線", "調布", "橋本", ["#F48FB1", "#AD1457"]),
    ("takao", "高尾線", "京王高尾線", "北野", "高尾山口", ["#9CCC65", "#558B2F"]),
    ("keibajo", "競馬場線", "京王競馬場線", "東府中", "府中競馬正門前", ["#FFB74D", "#EF6C00"]),
    ("dobutsuen", "動物園線", "京王動物園線", "高幡不動", "多摩動物公園", ["#FFD54F", "#A67C00"]),
    ("inokashira", "井の頭線", "京王井の頭線", "渋谷", "吉祥寺", ["#6C8CFF", "#1D3FA8"]),
]
ALIAS = {"新線新宿": "新宿"}
NOT_ON = {"keio_shinjuku": {"初台", "幡ヶ谷", "幡ケ谷"}}


def main():
    with ThreadPoolExecutor(3) as ex:
        soups = list(ex.map(lambda l: wiki_topology.get_soup(l[2]), LINES))
    ids, segments = {}, []
    for (seg_id, name, _, start, end, color), soup in zip(LINES, soups):
        runs = [[(ALIAS.get(n, n), km) for n, km in r] for r in wiki_topology.station_runs(soup)]
        for run in runs:
            names = [n for n, _ in run]
            if start in names and end in names:
                break
        else:
            sys.exit(f"❌ {name}：找不到含 {start}、{end} 的車站表 {[r[:3] for r in runs]}")
        part = [x for x in run[names.index(start):names.index(end) + 1] if x[0] not in NOT_ON.get(seg_id, ())]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"KO_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {[(s['name'], s['km']) for s in sts]}")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Keio", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
