#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 東京メトロ 9 線的 topology.json（里程取自日文維基各線「駅一覧」）

- 有楽町線與副都心線共用 和光市〜小竹向原 → 獨立成 wako_kotake，兩線從小竹向原分開。
  小竹向原〜池袋兩線車站同名但軌道不同，保留為各自的 segment（車站 id 相同）。
- 副站名（明治神宮前〈原宿〉等）去除，才能與他社同名站配對。
"""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
# id, 顯示名, 維基條目, 起站, 迄站, [深色, 淺色]
LINES = [
    ("ginza", "銀座線", "銀座線", "渋谷", "浅草", ["#FFAA33", "#FF9500"]),
    ("marunouchi", "丸ノ内線", "丸ノ内線", "荻窪", "池袋", ["#FF5C63", "#F62E36"]),
    ("marunouchi_branch", "丸ノ内線分岐線", "丸ノ内線", "方南町", "中野坂上", ["#FF5C63", "#F62E36"]),
    ("hibiya", "日比谷線", "日比谷線", "中目黒", "北千住", ["#C9CCC9", "#8E928E"]),
    ("tozai", "東西線", "東西線", "中野", "西船橋", ["#2FB9DE", "#009BBF"]),
    ("chiyoda", "千代田線", "千代田線", "代々木上原", "北綾瀬", ["#2FCB86", "#00A35A"]),
    ("wako_kotake", "有楽町線・副都心線（和光市〜小竹向原）", "有楽町線", "和光市", "小竹向原", ["#D9BE86", "#B08F4F"]),
    ("yurakucho", "有楽町線", "有楽町線", "小竹向原", "新木場", ["#D9BE86", "#B08F4F"]),
    ("hanzomon", "半蔵門線", "半蔵門線", "渋谷", "押上", ["#AC9BE0", "#7F68BE"]),
    ("namboku", "南北線", "南北線", "目黒", "赤羽岩淵", ["#22CDB6", "#009E8B"]),
    ("fukutoshin", "副都心線", "副都心線", "小竹向原", "渋谷", ["#C98A5C", "#9C5E31"]),
]


def main():
    wikis = list(dict.fromkeys(l[2] for l in LINES))
    with ThreadPoolExecutor(3) as ex:
        soups = dict(zip(wikis, ex.map(lambda w: wiki_topology.get_soup("東京メトロ" + w), wikis)))
    ids, segments = {}, []
    for seg_id, name, wiki, start, end, color in LINES:
        for run in wiki_topology.station_runs(soups[wiki]):
            run = [(re.sub(r"〈.*?〉", "", n), km) for n, km in run]
            names = [n for n, _ in run]
            if start in names and end in names:
                break
        else:
            sys.exit(f"❌ {name}：找不到含 {start}、{end} 的車站表")
        part = run[names.index(start):names.index(end) + 1]
        sts = []
        for n, km in part:
            ids.setdefault(n, f"TM_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": round(km - part[0][1], 2)})
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {start}–{end} {sts[-1]['km']}km")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Tokyo_Metro", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
