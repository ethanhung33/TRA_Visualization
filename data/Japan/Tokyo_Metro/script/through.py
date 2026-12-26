#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
through.py — 直通他社（東急、東武、小田急、西武、東葉、埼玉）的列車：逐班查停靠頁，取得他社區間的實際到發時刻 → json/raw_through.json

各站時刻表只有 Metro 站；停靠頁（/api/stop）會列出整班車，包含東急與更遠的相鉄、横浜高速、東武等。
每班車一次請求，單線程、每次間隔 0.5 秒。邊抓邊存，中斷後重跑只補沒查過的；403／429 立即停止。

用法：py script/through.py [--count]      # --count 只列出要查幾次
raw_through.json：{"weekday|列車 id": [[站名, 到, 發], ...]}（分鐘，隔天凌晨為 1440 以上）
"""
import json
import sys

from convert_timetable import Data, JSON_DIR, LIMITED, clean, other_ends, tokyu_ends
from arrivals import API, DATES, iso

import polite   # tools/，convert_timetable 已加入 sys.path

polite.INTERVAL = 0.5      # 改點後才跑一次，所以比平常快；不要再調小（駅探 0.25 秒連抓三千頁後被封鎖）
OUT = JSON_DIR / "raw_through.json"


def minutes(value, schedule):
    if not value:
        return None
    return (int(value[8:10]) - int(DATES[schedule][8:10])) * 1440 + int(value[11:13]) * 60 + int(value[14:16])


def main():
    data = Data()
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    jobs = {}
    for sch, frags in data.fragments().items():
        for tr in data.join(frags)[0]:
            for _, op, stop in tokyu_ends(data, tr):
                jobs[f"{sch}|{op}"] = (sch, op, stop)
            # 直通東急的車查到的已是整班車，兩個 id 有一個查過就不用再查
            have = {f"{sch}|{tr['id']}", f"{sch}|{tr['last_id']}"}
            if tr["stops"][0][3] not in LIMITED and not have & (jobs.keys() | done.keys()):
                for _, op, stop, _ in other_ends(data, tr)[:1]:
                    jobs[f"{sch}|{op}"] = (sch, op, stop)
    todo = [k for k in jobs if k not in done]
    print(f"直通他社 {len(jobs)} 班，要查 {len(todo)} 班（約 {len(todo) * 0.6 / 60:.0f} 分）", flush=True)
    if "--count" in sys.argv:
        return

    def save():
        tmp = OUT.with_suffix(".tmp")
        tmp.write_text("{\n" + ",\n".join(json.dumps(k, ensure_ascii=False) + ":" + json.dumps(v, ensure_ascii=False, separators=(",", ":"))
                                          for k, v in done.items()) + "\n}\n", encoding="utf-8")
        tmp.replace(OUT)

    session, bad = polite.Session(), 0
    for i, key in enumerate(todo, 1):
        sch, op, stop = jobs[key]
        try:
            r = session.get(API, params={"numbering": stop[2], "operation": op, "datetime": iso(sch, stop[0]), "lang": "ja"}, timeout=30)
            stops = r.json().get("stops", []) if r.ok else []
        except (OSError, ValueError) as e:
            stops = []
            print("  ", key, repr(e)[:120], flush=True)
        if len(stops) < 2:
            bad += 1
            print("  ⚠️ 查不到", key, stop[1], flush=True)
            if bad > 20:
                sys.exit("失敗太多，停止（已查到的有存檔）")
            continue
        done[key] = [[clean(s["name"]), minutes(s.get("arrival_time"), sch), minutes(s.get("departure_time"), sch)] for s in stops]
        if i % 25 == 0 or i == len(todo):
            save()
            print(f"  {i}/{len(todo)}", flush=True)
    save()
    print(f"完成：{len(done)} 班，查不到 {bad} 班")


if __name__ == "__main__":
    main()
