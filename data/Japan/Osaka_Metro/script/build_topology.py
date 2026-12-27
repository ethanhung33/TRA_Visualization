#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_topology.py — 大阪メトロ 9 線＋北大阪急行 的 topology.json（里程取自日文維基各線「駅一覧」）

- 站名用現場與駅探的寫法（なんば、なかもず、あびこ），維基用的是漢字的正式名稱。
- 北大阪急行（箕面萱野〜江坂）全是御堂筋線直通車在跑，所以收在這裡，車站標 area。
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
RENAME = {"難波": "なんば", "中百舌鳥": "なかもず", "我孫子": "あびこ", "四天王寺前夕陽ケ丘": "四天王寺前夕陽ヶ丘"}
KITAKYU = "北大阪急行"
# id, 顯示名, 維基條目, 起站, 迄站, 路網圖線色 [深色, 淺色]
LINES = [
    ("kitakyu", "北大阪急行線", "北大阪急行電鉄南北線", "箕面萱野", "江坂", ["#E59A8C", "#A0522D"]),
    ("midosuji", "御堂筋線", "Osaka Metro御堂筋線", "江坂", "なかもず", ["#FF5F66", "#E5171F"]),
    ("tanimachi", "谷町線", "Osaka Metro谷町線", "大日", "八尾南", ["#B08BE0", "#522886"]),
    ("yotsubashi", "四つ橋線", "Osaka Metro四つ橋線", "西梅田", "住之江公園", ["#4FB0EC", "#0078BA"]),
    ("chuo", "中央線", "Osaka Metro中央線", "夢洲", "長田", ["#35CC96", "#019A66"]),
    ("sennichimae", "千日前線", "Osaka Metro千日前線", "野田阪神", "南巽", ["#FF85BA", "#E44D93"]),
    ("sakaisuji", "堺筋線", "Osaka Metro堺筋線", "天神橋筋六丁目", "天下茶屋", ["#CC9068", "#814721"]),
    ("nagahori", "長堀鶴見緑地線", "Osaka Metro長堀鶴見緑地線", "大正", "門真南", ["#C3E36B", "#7FA32B"]),
    ("imazatosuji", "今里筋線", "Osaka Metro今里筋線", "井高野", "今里", ["#FFA35C", "#EE7B1A"]),
    ("nanko", "南港ポートタウン線（ニュートラム）", "Osaka Metro南港ポートタウン線", "コスモスクエア", "住之江公園", ["#5CCBF5", "#00A0DE"]),
]


def main():
    with ThreadPoolExecutor(2) as ex:
        soups = list(ex.map(lambda l: wiki_topology.get_soup(l[2]), LINES))
    ids, segments = {}, []
    for (seg_id, name, _, start, end, color), soup in zip(LINES, soups):
        runs = [[(RENAME.get(n, n), km) for n, km in r] for r in (wiki_topology.station_runs(soup) if soup else [])]
        run = next((r for r in runs if (r[0][0], r[-1][0]) == (start, end)), None)
        if not run:
            sys.exit(f"❌ {name}：找不到 {start}–{end} 的車站表 {[(r[0], r[-1], len(r)) for r in runs]}")
        sts = []
        for n, km in run:
            ids.setdefault(n, f"OM_{len(ids) + 1:03d}")
            sts.append({"id": ids[n], "name": n, "km": km})
            if seg_id == "kitakyu" and n != end:
                sts[-1]["area"] = KITAKYU
        segments.append({"id": seg_id, "name": name, "map_color": color, "stations": sts})
        print(f"  {name}: {len(sts)} 站 {start}–{end} {sts[-1]['km']}km")
    (JSON_DIR / "topology.json").write_text(
        json.dumps({"operator_id": "Osaka_Metro", "segments": segments}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"共 {len(ids)} 站")


if __name__ == "__main__":
    main()
