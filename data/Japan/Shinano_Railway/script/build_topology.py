#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""維基「しなの鉄道線」「北しなの線」駅一覧 → topology.json（tools/wiki_topology.py）

しなの鉄道線的駅一覧連同直通的 JR 信越本線（篠ノ井–長野）寫成一張表；那段不是しなの鉄道的路線，
但幾乎所有列車都開到長野、北しなの線也從長野起算，所以保留，拆成獨立路段。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
BORDER = "篠ノ井"


def split_jr():
    path = JSON_DIR / "topology.json"
    topo = json.loads(path.read_text(encoding="utf-8"))
    main = topo["segments"][0]
    i = next(k for k, s in enumerate(main["stations"]) if s["name"] == BORDER)
    base = main["stations"][i]["km"]
    jr = {"id": "shinetsu_line", "name": "信越本線 (JR東日本)",
          "stations": [{**s, "km": round(s["km"] - base, 2)} for s in main["stations"][i:]]}
    main["stations"] = main["stations"][:i + 1]
    topo["segments"].insert(1, jr)
    path.write_text(json.dumps(topo, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  ✂️ {BORDER} 以西拆成 {jr['name']} {jr['stations'][-1]['km']}km")


if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Shinano_Railway", "SNR", [
        ("shinano_line", "しなの鉄道線", "しなの鉄道線"),
        ("kita_shinano_line", "北しなの線", "しなの鉄道北しなの線"),
    ])
    split_jr()
