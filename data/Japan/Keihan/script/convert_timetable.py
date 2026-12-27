#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 駅探 raw_timetable.json → 本專案「車次為中心」多 segment 格式

輸入：raw/raw_timetable.json（timetable.py 產生）
      每筆 = {code, type, stops:[{name, arr, dep}...]}（stops 已為行進順序、已跨夜處理）
輸出：json/timetable/timetable_weekday.json、timetable_holiday.json

多 segment 切分（移植自 TRA compile_train_data）：依拓樸判斷每站屬於哪些 segment，
相鄰兩站取共同 segment；換段時於交會站切開（交會站同時作為前段末站與後段首站）。
navitime 無通過站 → v 僅 0(起)/1(停)/3(訖)，不產生 2(通過)。
不在任何 segment 的站會被略過；切到只剩 <2 站的整段捨棄（如純支線區間車掃到的非幹線片段）。
"""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
import ekitan   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
OUTSIDE = set()      # 直通區間出現過的站（檢查有沒有混進不該有的）


def load_station_info():
    """從 topology.json 建 name → {id, segments:[...], km_map:{seg:km}}。"""
    with open(JSON_DIR / "topology.json", "r", encoding="utf-8") as f:
        topo = json.load(f)
    info = {}
    for seg in topo["segments"]:
        sid = seg["id"]
        for st in seg["stations"]:
            name = st["name"]
            if name not in info:
                info[name] = {"id": st["id"], "segments": [], "km_map": {}}
            info[name]["segments"].append(sid)
            info[name]["km_map"][sid] = st["km"]
    return info


def compile_train(raw, STATION_INFO):
    """把一班車的 stops 切成多 segment。回傳 segments 陣列或 []。"""
    valid = []
    for st in raw["stops"]:
        name = st["name"]
        if name in STATION_INFO:
            si = STATION_INFO[name]
            valid.append({"id": si["id"], "arr": st["arr"], "dep": st["dep"],
                          "segs": list(si["segments"]), "km_map": si["km_map"]})
    if len(valid) < 2:
        return []

    # 1) 決定每站的 true_seg（與下一站的共同段優先；否則沿用前站；否則自身第一段）
    for i in range(len(valid)):
        cur = valid[i]["segs"]
        if i < len(valid) - 1:
            nxt = valid[i + 1]["segs"]
            common = [s for s in cur if s in nxt]
            if common:
                valid[i]["true_seg"] = common[0]
                continue
        if i > 0:
            prev = valid[i - 1].get("true_seg")
            if prev and prev in cur:
                valid[i]["true_seg"] = prev
                continue
        valid[i]["true_seg"] = cur[0]

    # 2) 走訪、換段時於交會站切開
    compiled = []
    cur_seg = valid[0]["true_seg"]
    s_ids, t_times, v_types = [], [], []
    n = len(valid)

    def vtype(i):
        if i == 0:
            return 0
        if i == n - 1:
            return 3
        return 1

    for i in range(n):
        st = valid[i]
        v = vtype(i)
        if st["true_seg"] != cur_seg and cur_seg in st["segs"]:
            # 交會站：同時收尾前段、開啟後段
            s_ids.append(st["id"]); t_times.extend([st["arr"], st["dep"]]); v_types.append(v)
            if len(s_ids) > 1:
                compiled.append({"id": cur_seg, "s": s_ids, "t": t_times, "v": v_types})
            cur_seg = st["true_seg"]
            s_ids, t_times, v_types = [st["id"]], [st["arr"], st["dep"]], [v]
        else:
            if st["true_seg"] != cur_seg:
                # 罕見：換段但非交會站（navitime 幾乎不會發生）→ 直接續用，避免漏站
                cur_seg = st["true_seg"]
            s_ids.append(st["id"]); t_times.extend([st["arr"], st["dep"]]); v_types.append(v)

    if len(s_ids) > 1:
        compiled.append({"id": cur_seg, "s": s_ids, "t": t_times, "v": v_types})
    return compiled


def add_other(segs, raw, STATION_INFO):
    """京津線直通京都市営地下鉄東西線：御陵 以西的停靠 → is_other 段（面板列出，運行圖不畫）"""
    stops = raw["stops"]
    own = [i for i, st in enumerate(stops) if st["name"] in STATION_INFO]
    for part, at in ((stops[:own[0] + 1], 0), (stops[own[-1]:], len(segs))):
        if len(part) < 2:
            continue
        OUTSIDE.update(st["name"] for st in part if st["name"] not in STATION_INFO)
        segs.insert(at, {"id": "other_京都市営地下鉄",
                         "s": [STATION_INFO[st["name"]]["id"] if st["name"] in STATION_INFO else st["name"] for st in part],
                         "t": [x for st in part for x in (st["arr"], st["dep"])],
                         "v": [0] + [1] * (len(part) - 2) + [3], "is_other": True, "system_name": "京都市営地下鉄"})
    return segs


def convert_file(raw_list, out_name, STATION_INFO):

    trains, skipped = [], 0
    for raw in raw_list:
        segs = compile_train(raw, STATION_INFO)
        if segs:
            segs = add_other(segs, raw, STATION_INFO)
            trains.append({"no": raw["code"], "type": "快速特急" if "快速特急" in raw["type"] else raw["type"],
                           "segments": segs})
        else:
            skipped += 1
    trains.sort(key=lambda x: x["segments"][0]["t"][0])

    out_dir = JSON_DIR / "timetable"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / out_name, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, tr in enumerate(trains):
            f.write(json.dumps(tr, ensure_ascii=False, separators=(",", ":")) +
                    (",\n" if i < len(trains) - 1 else "\n"))
        f.write("]\n")
    print(f"🎉 {out_name}：{len(trains)} 班（略過 {skipped} 班不足）")


def main():
    STATION_INFO = load_station_info()
    days = ekitan.load_days(JSON_DIR)
    # 鋼索線（男山ケーブル）駅探沒有收錄 → 沿用 2026-06 從 navitime 取得的班表
    with open(RAW_DIR / "raw_cable.json", encoding="utf-8") as f:
        cable = json.load(f)
    for day in ("weekday", "holiday"):
        convert_file(days[day] + cable[day], f"timetable_{day}.json", STATION_INFO)
    print("直通地下鐵的站：", sorted(OUTSIDE))


if __name__ == "__main__":
    main()
