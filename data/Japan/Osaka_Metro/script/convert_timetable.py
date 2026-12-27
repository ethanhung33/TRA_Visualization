#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 大阪メトロ raw_timetable.json → 「車次為中心」格式

- 各站時刻表只有發車：終點到達＝前一站發車＋抽查的行駛分鐘（中位數），其他站到＝發。抓了列車頁的車用列車頁的到、發時刻。
- 直通阪急（堺筋線）：整班車取自 Hankyu 的 raw_timetable.json（同樣來自駅探，番号與時刻完全相同）。
- 直通近鉄（中央線）：取自 Kintetsu 的成品班表，以它在中央線區間的停靠時刻配對。
  兩者重爬後都要重跑這裡。行先在他社的車對不到、或對方有直通車沒用上，就中止不寫檔。
- 時刻表把進入阪急後的種別（準急）標在堺筋線，但線內每站都停 → type 改成普通，原標示留在 label，
  沿途種別寫進 _types（與 tools/through_types.py 對都營、東京メトロ的做法相同）。
- 新電車在活動日行駛臨時班表（raw_event.json）：平常的車標 exclude_dates，臨時班表的車標 dates。
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools"))
import ekitan   # noqa: E402
from interpolate_passes import PassInterpolator   # noqa: E402
from jp_station_name import clean_station_name   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JAPAN = ROOT / "data/Japan"
JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
SEG = {"御堂筋線": "midosuji", "谷町線": "tanimachi", "四つ橋線": "yotsubashi", "中央線": "chuo", "千日前線": "sennichimae",
       "堺筋線": "sakaisuji", "長堀鶴見緑地線": "nagahori", "今里筋線": "imazatosuji", "南港ポートタウン線": "nanko"}
BORDER = {"堺筋線": ("阪急", "Hankyu", "天神橋筋六丁目"), "中央線": ("近鉄", "Kintetsu", "長田")}
DAY_START = 180        # 3:00 前始發的車算前一天的深夜
LOCAL, SHORT_NAME = "普通", "大阪メトロ"
NEW_TRAM = "南港ポートタウン線"
# 官網公告的臨時班表日期（https://subway.osakametro.co.jp/guide/relief_service/index.php）：平日 PDF「A1」、土休日「M1」。
# 新公告的班表代號相同就把日期加進來；2027-01-10 是另一份「M2」，沒有收錄
EVENT_DATES = {"weekday": ["2026-12-28"],
               "holiday": ["2026-12-27", "2027-01-09", "2027-01-11", "2027-01-17", "2027-01-24", "2027-01-31"]}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def plain(name):
    return clean_station_name(name).replace("ヶ", "ケ")


def number(tx):
    return tx.split("-")[-1]


def topo_names(system):
    return {st["id"]: st["name"] for s in load(JAPAN / system / "json/topology.json")["segments"] for st in s["stations"]}


def page_stops(raw):
    return [[plain(s["sta"]), s["arr"], s["dep"]] for s in ekitan.to_stops(raw, DAY_START)]


def hankyu_trips(day):
    """→ {番号: 整班車 [[站, 到, 發]]}，只收經過堺筋線的車"""
    out = {}
    for t in load(JAPAN / "Hankyu/raw/raw_timetable.json")[day]:
        stops = page_stops(t["stops"])
        if "恵美須町" in {n for n, _, _ in stops} and len(stops) > len(out.get(t["no"], ())):
            out[t["no"]] = stops
    return out


def kintetsu_trips(day):
    """→ {番号: 整班車 [[站, 到, 發]]}，只收直通中央線的車"""
    names, out = topo_names("Kintetsu"), {}
    for t in load(JAPAN / f"Kintetsu/json/timetable/timetable_{day}.json"):
        if not any(g.get("system_name") == "大阪メトロ" for g in t["segments"]):
            continue
        stops = []
        for g in t["segments"]:
            for i, s in enumerate(g["s"]):
                n, a, d = plain(re.sub(r"（.*?）", "", names.get(s, s))), g["t"][2 * i], g["t"][2 * i + 1]
                if stops and stops[-1][0] == n:          # 境界站兩段各記一次
                    stops[-1][2] = d
                else:
                    stops.append([n, a, d])
        for x, y in zip(stops, stops[1:]):               # 近鉄班表的午夜後從 0 起算
            while y[1] < x[2] - 600:
                y[1] += 1440
            while y[2] < y[1] - 600:
                y[2] += 1440
        out[t["no"]] = stops
    return out


def find_trip(r, trips, line):
    """r 在自家區間的發車時刻都與 trip 相符（近鉄官網與駅探可能差 1 分）→ 番号；對不到回 None"""
    tol = 0 if line == "堺筋線" else 1
    deps, hits = [(plain(n), d) for d, n, _ in r["deps"]], []
    for no, stops in trips.items():
        at = {n: d for n, _, d in stops}
        gaps = [abs((at[n] - d + 720) % 1440 - 720) if n in at else 99 for n, d in deps]
        if max(gaps) <= tol:
            hits.append((sum(gaps), no != number(r["tx"]), no))
    hits.sort()
    if len(hits) > 1 and hits[0][:2] == hits[1][:2]:
        sys.exit(f"❌ {r['tx']} 對到不只一班：{hits}")
    return hits[0][2] if hits else None


def other_segment(stops, company, system, border_id, proper):
    """他社區間 → is_other 段。境界站用自家 id，其餘用站名"""
    border = plain(BORDER_NAME[border_id])
    return {"id": f"other_{company}", "s": [border_id if n == border else proper[n] for n, _, _ in stops],
            "t": [x for _, a, d in stops for x in (a, d)], "v": [0] + [1] * (len(stops) - 2) + [3],
            "is_other": True, "system_name": company, "system_path": f"data/Japan/{system}/"}


BORDER_NAME = {}


def main():
    topo = load(JSON_DIR / "topology.json")
    seg_ids = {s["id"]: {plain(st["name"]): st["id"] for st in s["stations"]} for s in topo["segments"]}
    raw, ip, output = load(RAW_DIR / "raw_timetable.json"), PassInterpolator(topo), {}
    for day, rs in load(RAW_DIR / "raw_event.json").items():
        raw[day] += [{**r, "event": True} for r in rs]
    BORDER_NAME.update({seg_ids[SEG[line]][name]: name for line, (_, _, name) in BORDER.items()})
    proper = {system: {plain(n): n for n in topo_names(system).values()} for _, system, _ in BORDER.values()}

    runs = defaultdict(list)                       # (線, 站, 下一站) → 發車到到達的分鐘
    for rs in raw.values():
        for r in rs:
            if "stops" in r:
                s = page_stops(r["stops"])
                for x, y in zip(s, s[1:]):
                    runs[r["line"], x[0], y[0]].append(y[1] - x[2])
    runs = {k: round(median(v)) for k, v in runs.items()}

    for day, records in raw.items():
        trips = {"堺筋線": hankyu_trips(day), "中央線": kintetsu_trips(day)}
        used, count, result, problems = {k: Counter() for k in trips}, Counter(), [], []
        for r in records:
            line, own = r["line"], seg_ids[SEG[r["line"]]]
            others, dest = [], plain(r["dest"])
            no = find_trip(r, trips[line], line) if line in trips else None
            if "stops" in r:
                stops = [s for s in page_stops(r["stops"]) if s[0] in own or s[0] in seg_ids["kitakyu"] and line == "御堂筋線"]
            else:
                stops = [[plain(n), d, d] for d, n, _ in r["deps"]]
                end = dest if dest in own else plain(BORDER[line][2])
                if stops[-1][0] != end:
                    arr = stops[-1][2] + runs[line, stops[-1][0], end]
                    stops.append([end, arr, arr])
            if no:
                company, system, border = BORDER[line]
                used[line][no] += 1
                trip = trips[line][no]
                shift = round((stops[0][2] - next(d for n, _, d in trip if n == stops[0][0])) / 1440) * 1440
                trip = [[n, a + shift, d + shift] for n, a, d in trip]
                k = next(i for i, s in enumerate(trip) if s[0] == plain(border))
                inbound = trip[0][0] not in own
                part = trip[:k + 1] if inbound else trip[k:]
                mine = stops[0] if inbound else stops[-1]
                if mine[0] != part[-1 if inbound else 0][0]:
                    sys.exit(f"❌ {r['tx']} 與直通車不在境界站相接：{mine} {part}")
                mine[1:] = part[-1 if inbound else 0][1:]       # 境界站的到、發以整班車為準
                others = [other_segment(part, company, system, own[plain(border)], proper[system])]
                count[line, "開來" if inbound else "開往"] += 1
            elif dest not in own and dest not in seg_ids["kitakyu"]:
                problems.append((line, r["tx"], r["dest"]))
            if any(y[1] < x[2] for x, y in zip(stops, stops[1:])):
                problems.append(("時刻倒退", r["tx"], stops))
            segments = []
            for seg in (["kitakyu", "midosuji"] if line == "御堂筋線" else [SEG[line]]):
                part = [s for s in stops if s[0] in seg_ids[seg]]
                if len(part) > 1:
                    segments.append({"id": seg, "s": [seg_ids[seg][n] for n, _, _ in part],
                                     "t": [x for _, a, d in part for x in (a, d)], "v": [0] + [1] * (len(part) - 2) + [3]})
            train = {"no": number(r["tx"]), "type": r["deps"][0][2], "segments": segments + others}
            train["segments"].sort(key=lambda g: g["t"][1])
            if train["type"] != LOCAL:
                if not others or len(stops) != len(own):
                    sys.exit(f"❌ {r['tx']} 標示 {train['type']}，但不是線內每站都停的直通車，要另外處理")
                path = [[LOCAL, SHORT_NAME], [train["type"], BORDER[line][0]]]
                train["label"], train["type"] = train["type"], LOCAL
                train["_types"] = path[::-1] if inbound else path
            if r.get("event"):
                train["operation"], train["dates"] = "irregular", EVENT_DATES[day]
            elif line == NEW_TRAM:
                train["exclude_dates"] = EVENT_DATES[day]
            ip.process_train(train)
            result.append(train)
        for line, u in used.items():
            problems += [(f"{line} 對方有、這裡沒有", no, trips[line][no][0], trips[line][no][-1]) for no in set(trips[line]) - set(u)
                         if not same_trip(trips[line][no], [trips[line][x] for x in u])]
            problems += [(f"{line} 兩班對到同一班", no) for no, n in u.items() if n > 1]
        if problems:
            sys.exit(f"❌ {day} {len(problems)} 個問題，不寫檔：\n" + "\n".join(map(str, problems[:20])))
        dup = ekitan.uniquify(result)
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        output[day] = result
        print(f"{day}：{len(result)} 班（番号重複 {dup}）{dict(Counter(r['line'] + ('（活動日）' if r.get('event') else '') for r in records))}\n  直通 {dict(count)}")
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:5]}｜無路可通 {list(ip.unreachable)[:5]}")
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    for day, result in output.items():
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def same_trip(stops, others):
    """途中換番号的車，阪急的原始資料會有內容相同的兩筆"""
    return any(stops == o for o in others)


if __name__ == "__main__":
    main()
