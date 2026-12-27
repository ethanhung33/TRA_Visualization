#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 小田急電鉄 raw_timetable.json → 「車次為中心」格式

- 同一班車在小田原線、江ノ島線、多摩線、箱根登山電車各列一次 → 以整班車的各站時刻合併。
- 途中換種別或番号的車（急行 在 新松田 變各駅停車…）切成兩班，以 coupled_with 標為直通。
- 特急（ロマンスカー）はこね＋えのしま 在相模大野分割／併結 → 往小田原的留全程，往江ノ島線的只留獨走段。
- 直通：代々木上原 以東＝東京メトロ千代田線（綾瀬 以東再接 JR 常磐線）；ふじさん 從 新松田 旁的連絡線進 JR 御殿場線。
- 只在箱根登山電車內跑的車只有發車時刻：終點到達＝發車＋抽查的行駛分鐘。
"""
import json
import re
import sys
import unicodedata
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

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
DAY_START = 180        # 3:00 前始發的車算前一天的深夜
LOCAL = {"各駅停車", "準急", "通勤準急", "急行", "通勤急行", "快速急行"}     # 其餘都是特急（ロマンスカー）
# 他社區間：(系統目錄, 面板上的公司名, 線)；站名讀對方的拓樸，排在前的優先（綾瀬 兩家都有）
OTHERS = [("Tokyo_Metro", "東京メトロ", "chiyoda"), ("JR_East", "JR東日本", "joban_line_1"), ("JR_Central", "JR東海", "gotemba_line")]
BORDER, OMOTE = "代々木上原", "表参道"
GOTEMBA, MATSUDA = "新松田", "松田"      # 小田急側的邊界站（ふじさん 不停）、JR 側的站


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Topo:
    def __init__(self):
        self.raw = load(JSON_DIR / "topology.json")
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.raw["segments"]}
        self.id = {n: i for s in self.seg.values() for n, i in s.items()}
        self.other = {}
        for key, name, line in OTHERS:
            segs = load(ROOT / "data/Japan" / key / "json/topology.json")["segments"]
            for st in next(s for s in segs if s["id"] == line)["stations"]:
                self.other.setdefault(clean_station_name(st["name"]), (st["name"], name, f"data/Japan/{key}/"))


def number(tx):
    return tx.split("-")[-1].split("_")[0]          # 同番号的另一筆會加 _1、_2


def kind(text):
    """「急行(新松田から各駅停車)」→ 急行；はこね → 特急はこね"""
    t = re.split(r"[:(]", unicodedata.normalize("NFKC", text))[0].strip()
    return t if t in LOCAL else f"特急{t}"


def with_terminal(trains, problems):
    """沒抓列車頁的車：用抽查的車（平日休日共用）補上終點到達時刻，寫進 stops"""
    runs = defaultdict(list)
    for t in trains:
        if "stops" in t:
            s = ekitan.to_stops(t["stops"], DAY_START)
            for x, y in zip(s, s[1:]):
                runs[x["sta"], y["sta"]].append(y["arr"] - x["dep"])
    for t in trains:
        if "stops" in t:
            continue
        stops = [[n, None, d] for d, n, _ in t["deps"]]
        end = clean_station_name(t["dest"])
        run = runs.get((clean_station_name(stops[-1][0]), end))
        if not run:
            problems["缺終點行駛分鐘", stops[-1][0], t["dest"]] += 1
        else:
            stops.append([end, stops[-1][2] + round(median(run)), None])
        t["stops"] = stops


def absorb(merged, problems):
    """同番号、停靠站全部包含在另一筆裡的紀錄 → 併進停靠站較多的那筆（種別與番号的標示也帶過去）"""
    by_no = defaultdict(list)
    for key, m in merged.items():
        for no in {no for no, _ in m["marks"].values()}:
            by_no[no].append(key)
    for keys in by_no.values():
        for small in sorted(keys, key=len):
            big = next((k for k in keys if k in merged and small in merged and len(k) > len(small) and set(small) < set(k)), None)
            if big:
                part = merged.pop(small)
                for at, mark in part["marks"].items():
                    merged[big]["marks"].setdefault(at, mark)
                problems["省略部分停靠站的重複紀錄，已合併", next(iter(part["marks"].values()))[1]] += 1


def pieces(m):
    """整班車 → [(番号, 種別, 停靠站)]；各站站頁上的番号或種別變了就在那站切開"""
    cuts = []
    for i, s in enumerate(m["stops"][:-1]):
        mark = m["marks"].get((s["sta"], s["dep"] % 1440))
        if mark and (not cuts or mark != cuts[-1][0]):
            cuts.append((mark, i if cuts else 0))
    ends = [i for _, i in cuts[1:]] + [len(m["stops"]) - 1]
    return [(no, typ, [dict(s) for s in m["stops"][a:z + 1]]) for ((no, typ), a), z in zip(cuts, ends)]


def couple(items, topo, problems):
    """併結的特急：共用區間只留往小田原的那班，往江ノ島線的從分割站開始／到併結站為止"""
    ltd = [t for t in items if t["type"] not in LOCAL]
    eno = [t for t in ltd if any(s["sta"] in topo.seg["enoshima"] and s["sta"] != "相模大野" for s in t["stops"])]
    for sub in eno:
        for main in ltd:
            if main in eno:
                continue
            a, b = sub["stops"], main["stops"]
            n = 0                                  # 開頭相同的發車數 → 之後分割
            while n < min(len(a), len(b)) and a[n]["sta"] == b[n]["sta"] and a[n]["dep"] == b[n]["dep"]:
                n += 1
            if n >= 1 and n < min(len(a), len(b)) and a[n]["sta"] == b[n]["sta"] and a[n]["arr"] == b[n]["arr"]:
                sub["stops"], act, at = a[n:], "split", a[n]["sta"]
            else:
                n = 0                              # 結尾相同的到達數 → 之前併結
                while n < min(len(a), len(b)) and a[-1 - n]["sta"] == b[-1 - n]["sta"] and a[-1 - n]["arr"] == b[-1 - n]["arr"]:
                    n += 1
                if not (n >= 1 and n < min(len(a), len(b)) and a[-1 - n]["sta"] == b[-1 - n]["sta"] and a[-1 - n]["dep"] == b[-1 - n]["dep"]):
                    continue
                sub["stops"], act, at = a[:len(a) - n], "merge", a[-1 - n]["sta"]
            sub["links"].append((main, at, act))
            main["links"].append((sub, at, act))
            problems["併結" if act == "merge" else "分割", at, main["type"], sub["type"]] += 1
            break


def own_segments(stops, topo, problems):
    segments = []

    def add(seg, *points):
        for p in points:
            if not segments or segments[-1]["id"] != seg:
                segments.append({"id": seg, "s": [], "t": [], "v": []})
            g = segments[-1]
            if g["s"] and g["s"][-1] == topo.seg[seg][p["sta"]]:
                continue
            g["s"].append(topo.seg[seg][p["sta"]])
            g["t"] += [p["arr"], p["dep"]]
            g["v"].append(1)

    for x, y in zip(stops, stops[1:]):
        a, b = x["sta"], y["sta"]
        pick = [s for s, st in topo.seg.items() if a in st and b in st]
        if pick:
            add(pick[0], x, y)
            continue
        problems["交會站未停，沿拓樸找路", a, b] += 1                          # 交給 PassInterpolator
        if not segments:
            add(next(s for s, st in topo.seg.items() if a in st), x)
        add(next(s for s, st in topo.seg.items() if b in st), y)
    for g in segments:
        g["v"][0], g["v"][-1] = 0, 3
    return segments


def other_segments(stops, topo, problems):
    """邊界站（自家 id）與以外的停靠站 → is_other 段，依公司切開，交界站兩段都有"""
    out = []
    for x, y in zip(stops, stops[1:]):
        far = [s["sta"] for s in (x, y) if s["sta"] not in topo.id]
        ops = [topo.other.get(n) for n in far]
        if None in ops:
            problems["不知道是哪家的站", *far] += 1
            return []
        # 兩站都在他社：交界站 綾瀬 記在メトロ，所以取非メトロ的那家
        _, name, path = max(ops, key=lambda o: [n for _, n, _ in OTHERS].index(o[1]))
        if not out or out[-1]["system_name"] != name:
            out.append({"id": f"other_{name}", "s": [], "t": [], "v": [], "is_other": True, "system_name": name, "system_path": path})
        for p in (x, y):
            sid = topo.id.get(p["sta"]) or topo.other[p["sta"]][0]
            if not out[-1]["s"] or out[-1]["s"][-1] != sid:
                out[-1]["s"].append(sid)
                out[-1]["t"] += [p["arr"], p["dep"]]
                out[-1]["v"].append(1)
    for g in out:
        g["v"][0], g["v"][-1] = 0, 3
    return out


def uehara_times(day):
    """経由千代田線的特急在 代々木上原 的通過時刻，取自 Tokyo_Metro 班表（兩邊相同，跨公司合併才接得起來）。
    → {(表參道 時刻, 是否往小田急): 代々木上原 時刻}"""
    base = ROOT / "data/Japan/Tokyo_Metro/json"
    names = {st["id"]: st["name"] for s in load(base / "topology.json")["segments"] for st in s["stations"]}
    out = {}
    for t in load(base / "timetable" / f"timetable_{day}.json"):
        for g in t["segments"]:
            names_in = [names.get(s) for s in g["s"]]
            if g["id"] == "chiyoda" and "ロマンスカー" in t["type"] and {OMOTE, BORDER} <= set(names_in):
                i, j = names_in.index(OMOTE), names_in.index(BORDER)
                out[g["t"][2 * i + 1] % 1440 if i < j else g["t"][2 * i] % 1440, i < j] = g["t"][2 * j] % 1440
    return out


def via_uehara(stops, topo, times, problems):
    """千代田線直通的特急不停 代々木上原 → 插入通過點當邊界站"""
    for i in range(1, len(stops)):
        a, b = stops[i - 1], stops[i]
        inbound = a["sta"] == OMOTE and b["sta"] in topo.id          # 從千代田線開進來
        if not inbound and not (b["sta"] == OMOTE and a["sta"] in topo.id) or BORDER in (a["sta"], b["sta"]):
            continue
        key = (a["dep"] % 1440 if inbound else b["arr"] % 1440)
        t = next((times[key + d, inbound] for d in (0, -1, 1) if (key + d, inbound) in times), None)
        if t is None:
            problems["Metro 班表找不到通過時刻，改用估計", a["sta"], b["sta"]] += 1
            t = a["dep"] + 6 if inbound else b["arr"] - 6
        else:
            t += a["dep"] // 1440 * 1440
        stops.insert(i, {"sta": BORDER, "arr": t, "dep": t, "pass": True})
        return


def via_shinmatsuda(stops, own):
    """ふじさん 不停 新松田（連絡線在站旁）→ 插入通過點當邊界站，時刻取 松田 前後一分"""
    for i, s in enumerate(stops):
        if s["sta"] != MATSUDA:
            continue
        out = i > 0 and stops[i - 1]["sta"] in own
        t = s["arr"] - 1 if out else s["dep"] + 1
        stops.insert(i if out else i + 1, {"sta": GOTEMBA, "arr": t, "dep": t, "pass": True})
        break


def build(item, topo, ip, times, problems):
    """停靠站 → 一班車（小田急區間＋他社區間）"""
    stops = item["stops"]
    via_shinmatsuda(stops, topo.id)
    via_uehara(stops, topo, times, problems)
    own = [i for i, s in enumerate(stops) if s["sta"] in topo.id]
    if len(own) < 2:
        problems["小田急不到兩站", item["no"], stops[0]["sta"], stops[-1]["sta"]] += 1
        return None
    lo, hi = own[0], own[-1]
    if (lo and stops[lo]["sta"] not in (BORDER, GOTEMBA)) or (hi < len(stops) - 1 and stops[hi]["sta"] not in (BORDER, GOTEMBA)) \
            or len(own) != hi - lo + 1:
        problems["邊界站不對", item["no"], stops[lo]["sta"], stops[hi]["sta"]] += 1
    segments = own_segments(stops[lo:hi + 1], topo, problems)
    before = other_segments(stops[:lo + 1], topo, problems) if lo else []
    after = other_segments(stops[hi:], topo, problems) if hi < len(stops) - 1 else []
    for s, inner, outer, i in ((stops[lo], segments[0], before[-1:], 0), (stops[hi], segments[-1], after[:1], -1)):
        if s.get("pass"):
            inner["v"][i] = 2
            for g in outer:
                g["v"][-1 - i] = 2          # 自家段頭（0）↔ 他社段尾（-1）
    train = {"no": item["no"], "type": item["type"], "segments": segments}
    ip.process_train(train)
    train["segments"] = before + train["segments"] + after
    return train


def main():
    topo = Topo()
    raw = load(RAW_DIR / "raw_timetable.json")
    ip = PassInterpolator(topo.raw)
    problems = Counter()
    (JSON_DIR / "timetable").mkdir(exist_ok=True)
    with_terminal([r for rs in raw.values() for r in rs], problems)
    for day, records in raw.items():
        merged = {}
        for r in records:
            stops = ekitan.to_stops(r["stops"], DAY_START)
            m = merged.setdefault(tuple((s["sta"], s["dep"] % 1440) for s in stops),
                                  {"stops": stops, "marks": {}, "opday": r.get("opday", "")})
            for d, n, typ in r["deps"]:
                mark = (number(r["tx"]), kind(typ))
                if m["marks"].setdefault((n, d % 1440), mark) != mark:
                    problems["同一站兩種番号或種別", n, str(mark), str(m["marks"][n, d % 1440])] += 1
        absorb(merged, problems)

        items, special, changed = [], Counter(), Counter()
        for m in merged.values():
            op, dates = ekitan.classify_operation(m["opday"])
            if m["opday"]:
                special[m["opday"], op] += 1
            prev = None
            for no, typ, stops in pieces(m):
                t = {"no": no, "type": typ, "stops": stops, "links": [], "op": op, "dates": dates}
                if prev:
                    prev["links"].append((t, stops[0]["sta"], "direct"))
                    t["links"].append((prev, stops[0]["sta"], "direct"))
                    changed[stops[0]["sta"], prev["type"], typ] += 1
                items.append(t)
                prev = t
        couple(items, topo, problems)

        result, times = [], uehara_times(day)
        for t in items:
            train = t["train"] = build(t, topo, ip, times, problems)
            if train is None:
                continue
            if t["op"] == "irregular":
                train["operation"], train["dates"] = "irregular", t["dates"]
            elif t["op"] == "except":
                train["exclude_dates"] = t["dates"]
            result.append(train)
        dup = ekitan.uniquify(result)
        for t in items:                            # 番号定案後才能互指
            links = [{"train_id": o["train"]["no"], "station_id": topo.id[sta], "action": act}
                     for o, sta, act in t["links"] if o["train"]]
            if t["train"] and links:
                t["train"]["coupled_with"] = links
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        (JSON_DIR / "timetable" / f"timetable_{day}.json").write_text(
            json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        through = Counter(s["system_name"] for t in result for s in t["segments"] if s.get("is_other"))
        print(f"{day}：{len(records)} 筆 → {len(result)} 班（番号重複 {dup}）{dict(Counter(t['type'] for t in result))}"
              f"\n  直通 {dict(through)}｜途中換番号/種別 {dict(changed)}")
        for k, n in special.items():
            print("  運転日", *k, n)
    for k, n in problems.most_common(40):
        print("  ⚠️", *k, n)
    print(f"內插通過站 {ip.stats['pass_added']}｜速度過高放棄 {list(ip.implausible)[:10]}｜無路可通 {list(ip.unreachable)[:10]}")


if __name__ == "__main__":
    main()
