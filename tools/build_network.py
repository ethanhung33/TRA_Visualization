#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_network.py — 全國路網圖的索引：data/<國家>/network_spec.json（手寫）→ network.json（產生）

前端的「全日本路網圖」直接讀各系統自己的 topology.json 與 stations_geo.json，**這裡不複製它們**；
network.json 只放跨系統才有的資訊：
  members    路徑、線色、線條樣式、座標檔位置
  line_kinds 線條樣式代表的種類（圖例）
  transfers  跨系統轉乘站（同名且距離 AUTO_KM 內自動配對 ＋ spec 的 extra_transfers）。相連的站算同一站；
             若會因此把同一條線上的兩站（東京、大手町）併成一站，那一對改記成 [a, b, "walk"]：可步行轉乘，但不是同一站。
             extra_transfers 那一組最後加上 "walk" 則直接指定只算步行轉乘（機捷台北車站↔北門）
  weights    車站重要度，決定縮小時先印哪些站名：新幹線站 RAIL_BONUS ＋ 平日始發終到班次 × END_WEIGHT ＋ 停靠班次
             （只看停靠班次會讓大城市近郊的小站排在稚内、高知前面）。同名的轉乘站合計，異名的各算各的
  detour     各路段的找路成本倍率（1～2），班次越少越高：只看里程的話，名古屋→京都會選關西本線＋草津線
  geo_extra  借用組合系統座標檔時對不到的站（該站在組合系統已併入別站，見 station_links）
  names      與別站同名、又不是同一站的站改用的名稱（高鐵臺中，離臺鐵臺中很遠）：成員有寫 name_prefix 時才有
spec 的選用欄位（原樣寫進 network.json）：
  limited_dates  true＝每日一檔的系統（成員標 dated）都有班表的日期才能選，讀各系統的 available_dates.json
  through        false＝沒有跨公司直通車，不必比對合併
  transfer_walk  換公司時額外的步行分鐘（省略＝5），再加上使用者選的最短轉乘時間（預設 3）
  transfer_minutes  [[系統, 系統, 分鐘], …]：這兩家之間不用 transfer_walk（同在付費區附近的捷運）；寫成轉乘對的第三項
站 id 一律是「系統目錄名/原 id」，因為不同公司的站碼會重複（叡山與近鉄都有 E01）。

用法：py tools/build_network.py Japan（或 Taiwan）
新增系統、改站、重爬時刻表後重跑。需要先有各系統的 stations_geo.json。
"""
import sys
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUTO_KM = 0.5          # 再遠就常是「同名但其實是不同站」（阪急伊丹與 JR 伊丹 0.74 km）
RAIL_BONUS = 1000000
END_WEIGHT = 1000
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def km(p, q):
    return math.hypot((p[0] - q[0]) * 111.3 * math.cos(math.radians((p[1] + q[1]) / 2)), (p[1] - q[1]) * 111)


def daily_weight(jdir):
    """平日每站的重要度與每段的平均班次（不含他社區間、非每日行駛的車；直通他社的交界站不算始發終到）"""
    tdir = jdir / "timetable"
    f = next((tdir / n for n in ("timetable_weekday.json", "timetable_all.json") if (tdir / n).exists()), None)
    f = f or max(tdir.glob("timetable_*.json"), default=None)
    n, hops = defaultdict(int), defaultdict(int)
    for t in load(f) if f else []:
        if t.get("operation") == "irregular":
            continue
        segs = sorted((g for g in t["segments"] if not g.get("is_other")), key=lambda g: g["t"][0])
        if not segs:
            continue
        for s in {s for g in segs for s, v in zip(g["s"], g["v"]) if v != 2}:
            n[s] += 1
        for g in segs:
            for a, b in zip(g["s"], g["s"][1:]):
                hops[frozenset((a, b))] += 1
        other = {s for g in t["segments"] if g.get("is_other") for s in g["s"]}
        for s in (segs[0]["s"][0], segs[-1]["s"][-1]):
            if s not in other:
                n[s] += END_WEIGHT
    return n, hops


def build(country):
    base = ROOT / "data" / country
    spec = load(base / "network_spec.json")
    members, geo, name, extra, stops, rail, detour = [], {}, {}, {}, {}, set(), {}
    lines_of = defaultdict(set)          # 站 → 所在路段
    for m in spec["members"]:
        key = m["system"]
        jdir = base / key / "json"
        src = base / m.get("geo", key) / "json"
        g = load(src / "stations_geo.json")["stations"]
        links = load(src / "setting.json").get("station_links", {}) if "geo" in m else {}
        cnt, hops = daily_weight(jdir)
        for seg in load(jdir / "topology.json")["segments"]:
            pairs_ = list(zip(seg["stations"], seg["stations"][1:]))
            # 每個站間的雙向班次取中位數（不停靠的車已由各系統內插成通過站，也算在內）
            mid = sorted(hops[frozenset((a["id"], b["id"]))] for a, b in pairs_)[len(pairs_) // 2] if pairs_ else 0
            # 新幹線在找路時另有「優先」選項，且多為逐日列車、班次不具可比性
            if m.get("style") != "rail":
                detour[f"{key}/{seg['id']}"] = round(1 + min(1, 20 / max(mid, 1)), 2)
            for st in seg["stations"]:
                gid = f"{key}/{st['id']}"
                name[gid] = st["name"]
                lines_of[gid].add(f"{key}/{seg['id']}")
                stops[gid] = cnt.get(st["id"], 0)
                pos = g.get(st["id"])
                if pos is None and links.get(st["id"]) in g:
                    pos = extra[gid] = g[links[st["id"]]]
                if pos is None:
                    print(f"⚠️  沒有座標：{gid} {st['name']}")
                else:
                    geo[gid] = pos
                if m.get("style") == "rail":
                    rail.add(gid)
        unknown = set(m.get("segment_styles", {})) - {s["id"] for s in load(jdir / "topology.json")["segments"]}
        used = {m.get("style", "plain"), *m.get("segment_styles", {}).values()} - {k["style"] for k in spec.get("line_kinds", [])}
        if unknown or (used and "line_kinds" in spec):
            sys.exit(f"❌ {key}：segment_styles 沒有這些路段 {unknown}、line_kinds 沒有這些樣式 {used}")
        out = {"path": f"data/{country}/{key}/", "geo": f"data/{country}/{m.get('geo', key)}/json/stations_geo.json"}
        if (jdir / "available_dates.json").exists():
            out["dated"] = True
        out.update({k: m[k] for k in ("color", "line_colors", "style", "segment_styles") if k in m})
        members.append(out)

    sysof = lambda i: i.split("/")[0]
    pairs = {}                           # 依加入順序：自動配對的先算同一站
    by_name = defaultdict(list)
    for i in name:
        by_name[name[i]].append(i)
    for ids in by_name.values():
        for x, a in enumerate(ids):
            for b in ids[x + 1:]:
                if sysof(a) != sysof(b) and a in geo and b in geo and km(geo[a], geo[b]) <= AUTO_KM:
                    pairs[a, b] = None
    auto = len(pairs)
    forced = set()          # extra_transfers 最後寫了 "walk" 的
    for grp in spec.get("extra_transfers", []):
        on_foot = grp[-1] == "walk"
        grp = grp[:-1] if on_foot else grp
        ids = []
        for ref in grp:
            s, n = ref.split(":")
            hit = [i for i in by_name.get(n, []) if sysof(i) == s]
            if len(hit) != 1:
                print(f"❌ extra_transfers 找不到或不唯一：{ref} → {hit}")
                sys.exit(1)
            ids.append(hit[0])
        for b in ids[1:]:
            d = km(geo[ids[0]], geo[b])
            if d > 1:
                print(f"⚠️  extra_transfers 距離 {d:.2f} km：{grp[0]} ↔ {name[b]}")
            if (b, ids[0]) not in pairs:
                pairs[ids[0], b] = None
            if on_foot:
                forced.add((ids[0], b))

    minutes = {frozenset(x[:2]): x[2] for x in spec.get("transfer_minutes", [])}
    quick = lambda a, b: [minutes[frozenset((sysof(a), sysof(b)))]] if frozenset((sysof(a), sysof(b))) in minutes else []

    parent = {i: i for i in name}

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x
    # 相連的站算同一站，而且會連鎖（A↔B、B↔C 則 A 與 C 也是）。同一條線上的兩站不能併，否則前端無法分開選
    spot = {i: [i] for i in name}
    walks = set()
    for a, b in pairs:
        if (a, b) in forced:
            walks.add((a, b))
            continue
        x, y = find(a), find(b)
        if x == y:
            continue
        clash = [(p, q) for p in spot[x] for q in spot[y] if lines_of[p] & lines_of[q]]
        if clash:
            walks.add((a, b))
            print(f"🚶 {name[a]}（{sysof(a)}）↔ {name[b]}（{sysof(b)}）只算步行轉乘：{name[clash[0][0]]}、{name[clash[0][1]]} 在同一條線上")
            continue
        parent[x] = y
        spot[y] += spot.pop(x)
    total = defaultdict(int)
    for i in name:
        total[find(i), name[i]] += stops[i]
    hub = {(find(i), name[i]) for i in rail}
    weights = {i: total[find(i), name[i]] + (RAIL_BONUS if (find(i), name[i]) in hub else 0) for i in name}

    names = {}
    for m in spec["members"]:
        for i in name:
            if "name_prefix" in m and sysof(i) == m["system"] and any(find(j) != find(i) for j in by_name[name[i]]):
                names[i] = m["name_prefix"] + name[i]

    # 首頁有、路網圖卻沒有的系統
    for c in load(ROOT / "data/global.json")["countries"]:
        if c["id"] != country:
            continue
        for s in [s for g in c.get("groups", [c]) for s in g.get("systems", [])]:      # 觀光列車分頁沒有 systems
            if s["is_active"] and s["id"] not in {m["system"] for m in spec["members"]} \
                    and not load(base / s["id"] / "json/setting.json").get("compose"):
                print(f"⚠️  {s['id']} 不在 network_spec.json 的 members")

    out = base / "network.json"
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    out.write_text("{\n" + ",\n".join(f'"{k}":{dump(v)}' for k, v in (
        ("holiday_calendar", spec.get("holiday_calendar")), ("timezone_offset", spec["timezone_offset"]),
        ("transfer_filters", spec.get("transfer_filters", [])), ("line_kinds", spec.get("line_kinds", [])), ("members", members), ("transfers", [[a, b, "walk"] if (a, b) in walks else [a, b, *quick(a, b)] for a, b in sorted(pairs)]), ("geo_extra", extra), ("detour", detour), ("weights", weights),
        *((k, spec[k]) for k in ("limited_dates", "through", "transfer_walk") if k in spec), *([("names", names)] if names else []))) + "\n}\n",
        encoding="utf-8")
    print(f"✅ {out}：{len(members)} 系統、{len(name)} 站、轉乘 {len(pairs)} 對（自動 {auto}）、{out.stat().st_size/1000:.0f} KB")


if __name__ == "__main__":
    for c in sys.argv[1:]:
        build(c)
