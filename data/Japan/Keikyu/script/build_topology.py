#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_topology.py — 京急 5 線的車站與營業里程（里程取自官方全線時刻表 PDF 的「営業キロ」欄）"""
import json
from pathlib import Path

JSON_DIR = Path(__file__).parent.parent / "json"

# (segment, 名稱, [(站編號, 站名, km)])；本線從泉岳寺起算（泉岳寺–品川 1.2 km）
MAIN = """00 泉岳寺 -1.2, 01 品川 0, 02 北品川 0.7, 03 新馬場 1.4, 04 青物横丁 2.2, 05 鮫洲 2.7, 06 立会川 3.5, 07 大森海岸 4.8,
08 平和島 5.7, 09 大森町 6.5, 10 梅屋敷 7.2, 11 京急蒲田 8.0, 18 雑色 9.4, 19 六郷土手 10.6, 20 京急川崎 11.8, 27 八丁畷 13.1,
28 鶴見市場 13.8, 29 京急鶴見 15.3, 30 花月総持寺 16.1, 31 生麦 16.9, 32 京急新子安 18.3, 33 子安 19.3, 34 神奈川新町 20.0,
35 京急東神奈川 20.5, 36 神奈川 21.5, 37 横浜 22.2, 38 戸部 23.4, 39 日ノ出町 24.8, 40 黄金町 25.6, 41 南太田 26.5,
42 井土ヶ谷 27.7, 43 弘明寺 29.1, 44 上大岡 30.8, 45 屏風浦 33.0, 46 杉田 34.3, 47 京急富岡 36.7, 48 能見台 37.4,
49 金沢文庫 39.5, 50 金沢八景 40.9, 54 追浜 42.8, 55 京急田浦 44.5, 56 安針塚 47.1, 57 逸見 48.2, 58 汐入 49.2,
59 横須賀中央 49.9, 60 県立大学 51.1, 61 堀ノ内 52.3, 62 京急大津 53.1, 63 馬堀海岸 54.2, 64 浦賀 55.5"""
AIRPORT = """11 京急蒲田 0, 12 糀谷 0.9, 13 大鳥居 1.9, 14 穴守稲荷 2.6, 15 天空橋 3.3, 16 羽田空港第3ターミナル 4.5,
17 羽田空港第1・第2ターミナル 6.5"""
DAISHI = "20 京急川崎 0, 21 港町 1.2, 22 鈴木町 2.0, 23 川崎大師 2.5, 24 東門前 3.2, 25 大師橋 3.8, 26 小島新田 4.5"
ZUSHI = "50 金沢八景 0, 51 六浦 1.3, 52 神武寺 4.1, 53 逗子・葉山 5.9"
KURIHAMA = """61 堀ノ内 0, 65 新大津 0.8, 66 北久里浜 1.7, 67 京急久里浜 4.5, 68 YRP野比 7.2, 69 京急長沢 8.5, 70 津久井浜 9.7,
71 三浦海岸 11.2, 72 三崎口 13.4"""


def stations(text, offset=0):
    out = []
    for item in text.replace("\n", " ").split(","):
        code, name, km = item.split()
        out.append({"id": f"KK{code}", "name": name, "km": round(float(km) + offset, 1)})
    return out


def main():
    topo = {"operator_id": "Keikyu", "segments": [
        {"id": "main", "name": "本線", "stations": stations(MAIN, 1.2)},
        {"id": "airport", "name": "空港線", "stations": stations(AIRPORT)},
        {"id": "daishi", "name": "大師線", "stations": stations(DAISHI)},
        {"id": "zushi", "name": "逗子線", "stations": stations(ZUSHI)},
        {"id": "kurihama", "name": "久里浜線", "stations": stations(KURIHAMA)},
    ]}
    for seg in topo["segments"]:
        km = [s["km"] for s in seg["stations"]]
        assert km == sorted(km) and len(set(km)) == len(km), seg["id"]
    ids = {s["id"]: s["name"] for seg in topo["segments"] for s in seg["stations"]}
    assert len(ids) == 73, len(ids)
    (JSON_DIR / "topology.json").write_text(json.dumps(topo, ensure_ascii=False, indent=2), encoding="utf-8")
    print(len(ids), "站")


if __name__ == "__main__":
    main()
