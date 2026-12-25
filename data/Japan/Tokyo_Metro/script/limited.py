#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
limited.py — 直通他社的座席指定列車（THライナー、ロマンスカー、S-TRAIN）整班車的時刻 → json/raw_limited.json

各站時刻表只列「能上車」的發車，Metro 線內只供下車的車會缺一段或整班不見，所以另外處理：
1. 站頁上有的車：以列車 id 查官網停靠頁（/api/stop），取得含他社區間的整班車。
   上行 THライナー 在 霞ケ関 以後才能上車，站頁寫成「各駅停車 恵比寿行」。
2. Metro 站頁上完全沒有的車（ロマンスカー 北千住行、S-TRAIN 豊洲行）：從駅探的小田急、西武站頁找出，再查列車頁。

約 50 次請求、一分鐘，單線程；403／429 立即停止。改點後與 timetable.py 一起重跑。
raw_limited.json：{"weekday": [{id, no, type, dest, stops: [[站名, 到, 發], ...]}, ...]}（id 為空＝來自駅探）
"""
import json
import re
import sys
import unicodedata

from convert_timetable import Data, JSON_DIR, LIMITED, clean
from arrivals import API, iso
from through import minutes

import ekitan   # tools/
import polite

polite.INTERVAL = ekitan.INTERVAL = 1.0
ekitan.COOLDOWNS = ()
# 駅探 lineId → (要看的站, 行先, 種別的寫法, 本專案的種別)。停車站不同的車要各有一站看得到
HIDDEN = {"10100": ({"町田", "成城学園前"}, {"北千住"}, r"メトロ", "特急ロマンスカー"),
          "10500": ({"所沢"}, {"豊洲"}, r"S.TRAIN", "S-TRAIN")}


def main():
    data, session = Data(), polite.Session()
    out = {}
    for sch, frags in data.fragments().items():
        out[sch] = []
        for tr in data.join(frags)[0]:
            t, name, code, kind, _, dest = tr["stops"][0]
            up_th = kind != "THライナー" and dest == "恵比寿" and name == "霞ケ関" and not tr["origin"]
            if kind not in LIMITED and not up_th:
                continue
            r = session.get(API, params={"numbering": code, "operation": tr["id"], "datetime": iso(sch, t), "lang": "ja"}, timeout=30)
            stops = [[clean(s["name"]), minutes(s.get("arrival_time"), sch), minutes(s.get("departure_time"), sch)]
                     for s in r.json()["stops"]]
            out[sch].append({"id": tr["id"], "no": tr["no"], "type": "THライナー" if up_th else kind, "dest": dest, "stops": stops})
    for lid, (stations, dests, pattern, kind) in HIDDEN.items():
        first = {}
        for name, path in ekitan.named_direction_links(lid, stations):
            first.setdefault(name, path)
        if set(first) != stations:
            sys.exit(f"駅探 {lid} 找不到 {stations - set(first)}")
        for sch, dw in ekitan.DAYS.items():
            found = {}
            for path in first.values():
                for tx, _, typ, dest, url in ekitan.station_page(path, dw):
                    if dest in dests and re.search(pattern, unicodedata.normalize("NFKC", typ).replace("−", "-")):
                        found[tx] = (dest, url)
            for tx, (dest, url) in found.items():
                page = ekitan.parse_train(ekitan.get(ekitan.BASE + url))
                stops = [[unicodedata.normalize("NFKC", clean(n)), a, d] for n, a, d in page["stops"]]
                out[sch].append({"id": "", "no": tx.split("-")[-1], "type": kind, "dest": dest, "opday": page["opday"], "stops": stops})
    if ekitan.FAILS:
        sys.exit(f"失敗，不寫檔：{ekitan.FAILS}")
    (JSON_DIR / "raw_limited.json").write_text(
        "{" + ",\n".join(f'"{d}":[\n' + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rs) + "]"
                         for d, rs in out.items()) + "}", encoding="utf-8")
    for d, rs in out.items():
        for r in rs:
            print(d, r["type"], r["no"], r.get("opday", ""), " ".join(f"{n}{(b if b is not None else a) // 60}:{(b if b is not None else a) % 60:02d}" for n, a, b in r["stops"]))


if __name__ == "__main__":
    main()
