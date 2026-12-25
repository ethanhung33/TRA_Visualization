#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 東急電鉄 9 線的 topology.json（里程取自日文維基各線「駅一覧」）

- 東横線與目黒線在 田園調布〜日吉、田園都市線與大井町線在 二子玉川〜溝の口 是並行的複々線，
  各自保留為自己的 segment（車站 id 相同），列車由 convert_timetable.py 分到實際走的那條。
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
    ("toyoko", "東横線", "東急東横線", "渋谷", "横浜", ["#FF5A6E", "#DA0442"]),
    ("meguro", "目黒線", "東急目黒線", "目黒", "日吉", ["#3FA9F5", "#009CD2"]),
    ("shin_yokohama", "東急新横浜線", "東急新横浜線", "日吉", "新横浜", ["#B77BD6", "#8A3FA8"]),
    ("denentoshi", "田園都市線", "東急田園都市線", "渋谷", "中央林間", ["#3CC79A", "#20A288"]),
    ("oimachi", "大井町線", "東急大井町線", "大井町", "溝の口", ["#FFA24D", "#F18C43"]),
    ("ikegami", "池上線", "東急池上線", "五反田", "蒲田", ["#F59AC0", "#EE86A7"]),
    ("tamagawa", "東急多摩川線", "東急多摩川線", "多摩川", "蒲田", ["#D66BA0", "#AE0378"]),
    ("setagaya", "世田谷線", "東急世田谷線", "三軒茶屋", "下高井戸", ["#FFE05C", "#D9B400"]),
    ("kodomonokuni", "こどもの国線", "こどもの国線", "長津田", "こどもの国", ["#6FA8FF", "#0071BE"]),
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
        part = run[names.index(start):names.index(end) + 1]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"TK_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {start}–{end} {sts[-1]['km']}km")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Tokyu", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
