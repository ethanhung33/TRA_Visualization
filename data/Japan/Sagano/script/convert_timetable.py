#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 嵯峨野観光鉄道 raw_timetable.json（駅探）→ timetable/timetable_all.json

單一路線、各站皆停，每班就是一個 segment（sagano_line）。平日頁與休日頁合併：
定期列車每個營運日都開（營運日由 available_date.py 限定），臨時列車（8127 等）標
operation: irregular + dates，由前端依日期顯示。
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"


def main():
    with open(JSON_DIR / "topology.json", encoding="utf-8") as f:
        name_to_id = {st["name"]: st["id"] for seg in json.load(f)["segments"] for st in seg["stations"]}

    days = ekitan.load_days(JSON_DIR)
    trains = {}
    for raw in days["weekday"] + days["holiday"]:
        stops = raw["stops"]
        item = {
            "no": raw["code"],
            "type": "トロッコ",
            "segments": [{"id": "sagano_line",
                          "s": [name_to_id[s["name"]] for s in stops],
                          "t": [v for s in stops for v in (s["arr"], s["dep"])],
                          "v": [0] + [1] * (len(stops) - 2) + [3]}],
        }
        # 定期列車的運転日是整季（「3月1日〜12月29日運転・…運休」），由營運日清單處理
        if "運休" not in raw["opday"] and raw["opday"]:
            item["operation"], item["dates"] = "irregular", ekitan.classify_operation(raw["opday"])[1]
        trains[raw["code"]] = item

    out = sorted(trains.values(), key=lambda x: x["segments"][0]["t"][0])
    if not out:
        sys.exit("❌ 0 班，不寫檔")
    out_dir = JSON_DIR / "timetable"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "timetable_all.json", "w", encoding="utf-8") as f:
        f.write("[\n" + ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in out) + "\n]\n")
    print(f"🎉 timetable_all.json：{len(out)} 班（臨時 {sum('dates' in t for t in out)}）")


if __name__ == "__main__":
    main()
