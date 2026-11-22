#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compose_topology.py — 組合系統（setting.json 有 compose）→ 合併後的 json/topology.json

前端 main.js::setupComposite 在瀏覽器裡即時拼拓樸，**不讀這個檔**；它只給離線工具用
（tools/build_station_geo.py、tools/schematic_layout.py 產生路網圖座標）。規則必須與前端一致：
  - segment id = 「成員目錄名/原 id」，compose 的 segments 白名單外的段略過
  - 站 id 套 station_links（成員站 id → 合併後站 id）

用法：py tools/compose_topology.py Japan/Hokuriku
成員拓樸或 compose 設定改過後要重跑，再跑 build_station_geo。
"""
import sys
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def compose(key):
    jdir = ROOT / "data" / key / "json"
    cset = json.loads((jdir / "setting.json").read_text(encoding="utf-8"))
    links = cset.get("station_links", {})
    segments = []
    for c in cset["compose"]:
        path = c["path"].rstrip("/")
        mkey = path.split("/")[-1]
        # 白名單：字串＝整段；{id, start, end}＝只取該區間（同 main.js）
        keep = ({(x if isinstance(x, str) else x["id"]): (None if isinstance(x, str) else x)
                 for x in c["segments"]} if c.get("segments") else None)
        topo = json.loads((ROOT / path / "json" / "topology.json").read_text(encoding="utf-8"))
        for seg in topo["segments"]:
            if keep is not None and seg["id"] not in keep:
                continue
            sts = seg["stations"]
            tr = keep and keep.get(seg["id"])
            if tr:
                names = [s["name"] for s in sts]
                i, j = names.index(tr["start"]), names.index(tr["end"])
                sts = sts[min(i, j):max(i, j) + 1]
            segments.append({**seg, "id": f"{mkey}/{seg['id']}",
                             "stations": [{**st, "id": links.get(st["id"], st["id"])} for st in sts]})
    out = jdir / "topology.json"
    out.write_text(json.dumps({"operator_id": cset["system_id"], "composed": True, "segments": segments},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    n = len({st["id"] for s in segments for st in s["stations"]})
    print(f"✅ {out}：{len(segments)} segment、{n} 站")


if __name__ == "__main__":
    for k in sys.argv[1:]:
        compose(k)
