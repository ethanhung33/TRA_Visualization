#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 都営交通 6 線的 topology.json

站序與站號取自 ODPT（raw_railway.json），里程取自日文維基「駅一覧」（ODPT 沒有里程）。
- 同名站共用一個 id（三田、大門、神保町、春日、森下、蔵前、熊野前）。
- 大江戸線是「6」字形，都庁前經過兩次 → 切成 oedo_east（都庁前→飯田橋→清澄白河）與
  oedo_main（清澄白河→六本木→新宿→都庁前→光が丘），每段內站 id 不重複。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import wiki_topology                                 # noqa: E402

from wikitable import table_to_grid, flat_columns    # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
OEDO_SPLIT = 15        # 清澄白河 的站序
# ODPT 路線, segment id, 顯示名, 維基條目, [深色, 淺色]
LINES = [
    ("Asakusa", "asakusa", "浅草線", "都営地下鉄浅草線", ["#FF6F7A", "#E85298"]),
    ("Mita", "mita", "三田線", "都営地下鉄三田線", ["#4D9DE0", "#0067B0"]),
    ("Shinjuku", "shinjuku", "新宿線", "都営地下鉄新宿線", ["#BFD13A", "#8A9A12"]),
    ("Oedo", "oedo", "大江戸線", "都営地下鉄大江戸線", ["#EE5C8A", "#B6007A"]),
    ("Arakawa", "arakawa", "都電荒川線", "都電荒川線", ["#F48FB1", "#C2185B"]),
    ("NipporiToneri", "nippori_toneri", "日暮里・舎人ライナー", "日暮里・舎人ライナー", ["#C39BE8", "#8E44AD"]),
]


def loose(name):
    return re.sub(r"（.*?）", "", name).replace("ヶ", "ケ")


def tram_run(soup):
    """都電的表用「停留場名」，共用的 station_runs 認不得。"""
    for tb in soup.find_all("table", class_="wikitable"):
        grid, is_th = table_to_grid(tb)
        cols, depth = flat_columns(grid, is_th)
        if "停留場名" in cols and "累計キロ" in cols:
            n, k = cols.index("停留場名"), cols.index("累計キロ")
            return [(r[n], float(r[k])) for r in grid[depth:] if re.fullmatch(r"\d+(\.\d+)?", str(r[k]))]
    return []


def main():
    raw = json.loads((RAW_DIR / "raw_railway.json").read_text(encoding="utf-8"))
    order = {r["owl:sameAs"].split(".")[-1]: [s["odpt:station"] for s in r["odpt:stationOrder"]] for r in raw["railways"]}
    info = {s["owl:sameAs"]: (s["dc:title"].replace("ヶ", "ケ"), s["odpt:stationCode"].replace("-", "")) for s in raw["stations"]}
    ids, segments = {}, []
    for key, seg_id, name, wiki, color in LINES:
        soup = wiki_topology.get_soup(wiki)
        sts = [info[s] for s in order[key]]
        if key == "Arakawa":
            run = tram_run(soup)
        else:
            run = max(wiki_topology.station_runs(soup), key=len)
        if key == "Oedo":      # 維基的表只列一次都庁前；繞回來的那一次補在 新宿(27.8) 之後
            run.insert(28, ("都庁前", 28.6))
        if len(run) != len(sts):
            sys.exit(f"❌ {name}：維基 {len(run)} 站、ODPT {len(sts)} 站")
        for (w, _), (n, _) in zip(run, sts):
            if loose(w) != loose(n):
                print(f"   站名不同：維基 {w} / ODPT {n}")
        rows = []
        for (n, code), (_, km) in zip(sts, run):
            ids.setdefault(n, f"TOE_{code}")
            rows.append({"id": ids[n], "name": n, "km": km})
        parts = [(seg_id, name, rows)]
        if key == "Oedo":
            parts = [("oedo_east", "大江戸線（都庁前〜飯田橋〜清澄白河）", rows[:OEDO_SPLIT]),
                     ("oedo_main", "大江戸線（清澄白河〜六本木〜光が丘）", rows[OEDO_SPLIT - 1:])]
        for sid, nm, part in parts:
            base = part[0]["km"]
            segments.append({"id": sid, "name": nm, "map_color": color,
                             "stations": [{**s, "km": round(s["km"] - base, 2)} for s in part]})
            print(f"  {nm}: {len(part)} 站 {part[0]['name']}–{part[-1]['name']} {segments[-1]['stations'][-1]['km']}km")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Toei", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
