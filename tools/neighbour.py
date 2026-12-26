#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
neighbour.py — 直通車在他社區間的停靠，取自本專案另一個系統已轉好的班表

原始資料只有自家區間的系統（JR 東日本的東西線直通、近鉄從阪神開來的車…）用它補 is_other 段：
    nb = Neighbour("Tokyo_Metro", "weekday")
    hit = nb.after("中野", arr, same_no)      # 從 中野 往外開、時刻接得上的唯一一班
    segs = nb.segments(hit, border_id)        # → is_other 段（邊界站用自己系統的 id，其餘用站名）

只看對方「自家區間」的首末站來配對；對方之後再直通到第三家的區間也一併帶過來。
"""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# 系統目錄 → 面板上的公司名（與各系統既有的寫法一致）
NAMES = {"Tokyo_Metro": "東京メトロ", "JR_East": "JR東日本", "Hanshin": "阪神", "Kintetsu": "近鉄", "Odakyu": "小田急電鉄"}


def digits(no):
    m = re.search(r"\d+", no)
    return int(m[0]) if m else None


def near_no(a, b):
    """兩家的番号數字相同，或因上下行奇偶規則差 1（B485S ↔ 485Y、A611K ↔ 610Y）"""
    x, y = digits(a), digits(b)
    return x is not None and y is not None and abs(x - y) <= 1


class Neighbour:
    def __init__(self, system, day, name=None):
        base = ROOT / "data/Japan" / system / "json"
        self.name, self.path = name or NAMES[system], f"data/Japan/{system}/"
        topo = json.loads((base / "topology.json").read_text(encoding="utf-8"))
        self.names = {s["id"]: s["name"] for g in topo["segments"] for s in g["stations"]}
        self.starts, self.ends = defaultdict(list), defaultdict(list)
        for t in json.loads((base / "timetable" / f"timetable_{day}.json").read_text(encoding="utf-8")):
            segs = t["segments"]
            own = [i for i, g in enumerate(segs) if not g.get("is_other")]
            if not own:
                continue
            i, j = own[0], own[-1]
            stops = []
            for g in segs[i:j + 1]:
                for k, s in enumerate(g["s"]):
                    n = self.names.get(s, s)
                    if g["v"][k] != 2 and (not stops or stops[-1][0] != n):
                        stops.append((n, g["t"][2 * k], g["t"][2 * k + 1]))
            if len(stops) < 2:
                continue
            # 途中換番号的車，另一半的番号也算（JR 1516K 在綾瀬變成 1417K）
            nos = [t["no"]] + [c["train_id"] for c in t.get("coupled_with") or [] if c.get("action") == "direct"]
            trip = {"no": t["no"], "nos": nos, "stops": stops, "t": t, "head": segs[:i], "tail": segs[j + 1:]}
            self.starts[stops[0][0]].append(trip)
            self.ends[stops[-1][0]].append(trip)

    def after(self, border, arr, no=None, check=None, tol=(-1, 4)):
        return self._pick(self.starts[border], lambda s: s["stops"][0][2] - arr, no, check, tol)

    def before(self, border, dep, no=None, check=None, tol=(-1, 4)):
        return self._pick(self.ends[border], lambda s: dep - s["stops"][-1][1], no, check, tol)

    @staticmethod
    def _pick(trips, wait, no, check, tol):
        """時刻接得上（且番号相近／通過 check）的車；有好幾班時取等待最短的，仍分不出就放棄"""
        hit = [t for t in trips if tol[0] <= wait(t) <= tol[1]
               and (no is None or any(near_no(no, x) for x in t["nos"])) and (check is None or check(t))]
        hit.sort(key=wait)
        if len(hit) > 1 and wait(hit[0]) == wait(hit[1]):
            return None
        return hit[0] if hit else None

    def segments(self, trip, border_id, way):
        """way："after"＝往外開、"before"＝從外面開來。→ is_other 段（第三家的區間接在外側）"""
        stops = trip["stops"]
        ids = [n for n, _, _ in stops]
        ids[0 if way == "after" else -1] = border_id
        out = [{"id": f"other_{self.name}", "s": ids, "t": [x for _, a, d in stops for x in (a, d)],
                "v": [0] + [1] * (len(stops) - 2) + [3],
                "is_other": True, "system_name": self.name, "system_path": self.path}]
        beyond = [{**g, "s": [self.names.get(s, s) for s in g["s"]]} for g in trip["tail" if way == "after" else "head"]]
        return out + beyond if way == "after" else beyond + out
