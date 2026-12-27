#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 東京メトロ官網（transfer.tokyometro.jp）各站時刻表 → raw/raw_timetable.json

同一班車在各站的 id 與列車番号（train_no）相同，所以每站只查一次（一次回傳兩個方向、
平日＋休日），再由 convert_timetable.py 依 id 串成整班車，不必逐班查詢。

單線程、每次請求間隔 INTERVAL 秒；已抓到的站存在 raw_timetable.partial.jsonl，中斷後重跑會接續。
資料僅供個人使用：官網註明禁止轉載、改變。
"""
import json
import sys
import time
from pathlib import Path

import requests

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
RAW_DIR.mkdir(exist_ok=True)
PARTIAL = RAW_DIR / "raw_timetable.partial.jsonl"
OUT = RAW_DIR / "raw_timetable.json"
API = "https://transfer.tokyometro.jp/api/timetable"
INTERVAL = 2.0

LINES = {"G": 19, "M": 25, "H": 22, "T": 23, "C": 20, "Y": 24, "Z": 14, "N": 19, "F": 16}
CODES = [f"{p}{i:02d}" for p, n in LINES.items() for i in range(1, n + 1)] + ["Mb03", "Mb04", "Mb05"]
# 目黒〜白金高輪 與都營三田線共用：北行的三田線列車只列在三田線的站號
CODES += ["I01", "I02", "I03"]


def compact(code, data):
    boards = []
    for item in data["timetable_items"]:
        for d in item["timetables"]:
            boards.append({
                "line": item["line"]["name"],
                "dir": [x["id"] for x in item["line"]["directions"]],
                "dir_name": "/".join(x["name"] for x in item["line"]["directions"]),
                "company": item["line"]["directions"][0]["company"],
                "schedule": d["schedule"],
                # [id, 列車番号, 時刻, 種別, 列車名, 行先, 是否本站始發]
                "ops": [[o["id"], o["train_no"], o["time"][:16], o["type"], o["train_name"],
                         "/".join(o["destinations"]), int(o["departure"])] for o in d["operations"]],
            })
    return {"code": code, "name": data["timetable_items"][0]["station"]["name"], "boards": boards}


def main():
    done = {}
    if PARTIAL.exists():
        for line in PARTIAL.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            done[r["code"]] = r
    s = requests.Session()
    failed = []
    for code in CODES:
        if code in done:
            continue
        rec = None
        for attempt in range(3):
            time.sleep(INTERVAL * (1 + 5 * attempt))
            try:
                r = s.get(API, params={"numbering": code, "lang": "ja"}, timeout=30)
                if r.status_code in (403, 429):
                    print(f"被拒絕（{r.status_code}），停止；已抓到的站保留在 {PARTIAL.name}")
                    sys.exit(1)
                r.raise_for_status()
                rec = compact(code, r.json())
                break
            except (requests.RequestException, KeyError, IndexError, ValueError) as e:
                print(f"  {code} 第 {attempt + 1} 次失敗：{e}")
        if rec is None:
            failed.append(code)
            continue
        done[code] = rec
        with PARTIAL.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(code, rec["name"], sum(len(b["ops"]) for b in rec["boards"]), flush=True)
    if failed:
        print("失敗：", failed)
        sys.exit(1)
    OUT.write_text(json.dumps([done[c] for c in CODES], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    PARTIAL.unlink()
    print(f"完成：{len(CODES)} 站 → {OUT.name}")


if __name__ == "__main__":
    main()
