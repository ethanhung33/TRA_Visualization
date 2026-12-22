#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_topology.py — 名古屋鉄道 20 線拓樸（日文維基駅一覧）→ json/topology.json"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"

LINES = [
    ("nagoya_main_line", "名古屋本線", "名鉄名古屋本線"),
    ("toyokawa_line",    "豊川線",     "名鉄豊川線"),
    ("nishio_line",      "西尾線",     "名鉄西尾線"),
    ("gamagori_line",    "蒲郡線",     "名鉄蒲郡線"),
    ("mikawa_line_kaisen", "三河線(知立-碧南)", "名鉄三河線", ("知立", "碧南")),
    ("mikawa_line_yamasen", "三河線(知立-猿投)", "名鉄三河線", ("猿投",)),
    ("toyota_line",      "豊田線",     "名鉄豊田線"),
    ("tokoname_line",    "常滑線",     "名鉄常滑線"),
    ("airport_line",     "空港線",     "名鉄空港線"),
    ("chikko_line",      "築港線",     "名鉄築港線"),
    ("kowa_line",        "河和線",     "名鉄河和線"),
    ("chita_new_line",   "知多新線",   "名鉄知多新線"),
    ("inuyama_line",     "犬山線",     "名鉄犬山線"),
    ("kakamigahara_line", "各務原線",  "名鉄各務原線"),
    ("hiromi_line",      "広見線",     "名鉄広見線"),
    ("komaki_line",      "小牧線",     "名鉄小牧線"),
    ("tsushima_line",    "津島線",     "名鉄津島線"),
    ("bisai_line",       "尾西線",     "名鉄尾西線"),
    ("takehana_line",    "竹鼻線",     "名鉄竹鼻線"),
    ("hashima_line",     "羽島線",     "名鉄羽島線"),
    ("seto_line",        "瀬戸線",     "名鉄瀬戸線"),
]

if __name__ == "__main__":
    wiki_topology.build(JSON_DIR, "Meitetsu", "MT", LINES)
    # 犬山線營業里程的起點是枇杷島分岐点（東枇杷島以西 0.6km，無車站），維基表把東枇杷島列在
    # 分岐点「之前」0.6 → 從東枇杷島量起時其餘各站要加 0.6×2。
    path = JSON_DIR / "topology.json"
    topo = json.load(open(path, encoding="utf-8"))
    st = next(g for g in topo["segments"] if g["id"] == "inuyama_line")["stations"]
    assert st[0]["name"] == "東枇杷島" and st[1]["km"] < 1, "維基犬山線表格式變了"
    for s in st[1:]:
        s["km"] = round(s["km"] + 1.2, 2)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(topo, f, ensure_ascii=False, indent=1)
