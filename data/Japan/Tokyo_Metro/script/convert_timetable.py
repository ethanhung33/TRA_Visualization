#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 東京メトロ 各站時刻表 → 「車次為中心」格式

1. 同一 (平日/休日, id) 的各站發車紀錄依時刻串成一段。
2. 官網在 綾瀬、小竹向原、中野坂上 等處會換 id，但列車番号不變 → 以番号＋時刻接回同一班車。
   途中折返的車（丸ノ内線 荻窪→中野坂上→中野富士見町）連番号的 A/B 也會換 → 以數字＋行先＋非本站始發接回。
3. 各站時刻表沒有到達時刻：終點（或直通他社的邊界站）的到達時刻＝前一站發車＋該區間的行駛分鐘，
   行駛分鐘由 arrivals.py 抽查實際列車取得（raw_arrivals.json）。中間站只有發車時刻，到達＝發車。
   座席指定列車（THライナー、ロマンスカー、S-TRAIN）改用 limited.py 查到的整班車，含他社區間與只供下車的站。
4. 種別在途中改變的車（東西線快速過東陽町後顯示各駅停車、副都心線急行在有楽町線內各停）取優等種別。
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from interpolate_passes import PassInterpolator   # noqa: E402
from neighbour import Neighbour   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
METRO, TOEI = 113, 121
LOCAL = "各駅停車"
MERGE_GAP = 15      # 同番号的兩段相隔幾分鐘以內視為同一班車
LIMITED = ("THライナー", "特急ロマンスカー", "S-TRAIN")      # 整班車的時刻取自 limited.py

# 直通他社的邊界站：(線, 方向) → 站名。有楽町線/副都心線往和光市方向另依行先判斷（西武在小竹向原分出）
BORDER = {("C", "1"): "代々木上原", ("C", "0"): "綾瀬", ("T", "1"): "中野", ("T", "0"): "西船橋",
          ("H", "0"): "北千住", ("Z", "0"): "押上", ("Z", "1"): "渋谷", ("N", "0"): "赤羽岩淵",
          ("N", "1"): "目黒", ("F", "0"): "渋谷", ("Y", "0"): "渋谷", ("I", "0"): "白金高輪"}
# 站號開頭 → 該線的 segment（依優先順序）
SEGS = {"G": ["ginza"], "M": ["marunouchi", "marunouchi_branch"], "Mb": ["marunouchi_branch", "marunouchi"],
        "H": ["hibiya"], "T": ["tozai"], "C": ["chiyoda"], "Y": ["wako_kotake", "yurakucho", "fukutoshin"],
        "F": ["wako_kotake", "fukutoshin", "yurakucho"], "Z": ["hanzomon"], "N": ["namboku"], "I": ["namboku"]}


def clean(name):
    return re.sub(r"（.*?）|〈.*?〉", "", name).replace("麴", "麹")


def letter(code):
    return re.sub(r"\d", "", code)


def family(code):
    """会互相直通的線：列車番号只在同一組內唯一（銀座線與丸ノ内線會用到相同番号）。"""
    return {"F": "Y", "I": "N"}.get(code[0], code[0])


def digits(no):
    m = re.match(r"[AB]?(\d+)", no)
    return int(m[1]) if m else None


# 直通 JR 的邊界站：東西線（中野、西船橋）、千代田線⇄常磐緩行線（綾瀬）
JR_BORDERS = {"T": ("中野", "西船橋"), "C": ("綾瀬",)}


def jr_ends(jr, tr, stops, train):
    """直通 JR 的列車：JR 區間取自本專案的 JR_East 班表（兩家的番号數字相同或差 1，以此加上邊界站時刻配對）。

    → [(方向, 要補的段)]；沒配到的段是 None（西船橋 開往東葉的車也會在這裡，由 raw_through.json 補）。
    """
    borders = JR_BORDERS.get(tr["stops"][0][2][0], ())
    (t0, first, *_), (t9, last, _) = tr["stops"][0], stops[-1]
    ids, out = train["segments"], []
    # 綾瀬 有兩種 JR 列車：往取手的（要的）與往北千住的（就是 Metro 這班自己）
    if last in borders and tr["stops"][-1][5] != last:
        hit = jr.after(last, t9, tr["no"], lambda x: x["stops"][1][0] != "北千住", (-1, 6))
        out.append(("out", hit and jr.segments(hit, ids[-1]["s"][-1], "after")))
    if first in borders and not tr["origin"]:
        hit = jr.before(first, t0, tr["no"], lambda x: x["stops"][-2][0] != "北千住", (-1, 6))
        out.append(("in", hit and jr.segments(hit, ids[0]["s"][0], "before")))
    return out


class MitaThrough:
    """目黒～白金高輪 與南北線共用軌道的三田線列車：補上白金高輪以北的都営區間，取自本專案的 Toei 班表。

    兩家對同一班車用同一個車次（都営有時加 a、b 或「|線」後綴），以車次＋白金台的時刻配對。
    """
    BORDER, KEY = "白金高輪", "白金台"

    def __init__(self, schedule):
        toei = JSON_DIR.parents[1] / "Toei" / "json"
        self.trains = defaultdict(list)
        if not toei.exists():
            return
        topo = json.loads((toei / "topology.json").read_text(encoding="utf-8"))
        names = {s["id"]: s["name"] for g in topo["segments"] for s in g["stations"]}
        for t in json.loads((toei / "timetable" / f"timetable_{schedule}.json").read_text(encoding="utf-8")):
            for g in t["segments"]:
                if g["id"] != "mita" or g.get("is_other"):
                    continue
                stops = [(names[s], g["t"][2 * i], g["t"][2 * i + 1]) for i, s in enumerate(g["s"]) if g["v"][i] != 2]
                if self.KEY in [s[0] for s in stops]:
                    self.trains[t["no"].split("|")[0].rstrip("ab")].append(stops)

    def attach(self, train, no, stops, border_id):
        """stops：Metro 端的 [(分, 站名, 線)]。→ 是否為三田線的車、是否配到（None＝不是三田線的車）"""
        at = {s[1]: s[0] for s in stops}
        if self.KEY not in at or "麻布十番" in at:
            return None
        hit = [s for s in self.trains[no] if any(n == self.KEY and abs(d - at[self.KEY]) <= 1 for n, _, d in s)]
        if len(hit) != 1:
            return False
        i = [s[0] for s in hit[0]].index(self.BORDER)
        north = stops[-1][1] == self.BORDER
        part = hit[0][i:] if north else hit[0][:i + 1]
        if len(part) < 2:
            return None      # 白金高輪始發／終到，沒有開進三田線
        seg = {"id": "toei_mita", "s": [border_id if n == self.BORDER else n for n, _, _ in part],
               "t": [x for _, a, d in part for x in (a, d)], "v": [0] + [1] * (len(part) - 2) + [3],
               "is_other": True, "system_name": "都営交通", "system_path": "data/Japan/Toei/"}
        train["segments"].insert(len(train["segments"]) if north else 0, seg)
        return True


class TokyuThrough:
    """直通東急（與東武、小田急等 OTHER 各公司）的列車：補上邊界站以遠的停靠時刻，取自 through.py 逐班查到的 raw_through.json。

    相鉄、横浜高速 還沒有收錄，所以沒有 system_path（面板只列站名時刻，不能點）；
    收錄後在 PATHS 填上路徑再重跑即可。與下一家公司的交界站在兩段各記一次。
    """
    NEXT = {"新横浜": "相模鉄道", "横浜": "横浜高速鉄道"}     # 東急區間到這站為止 → 之後的公司
    PATHS = {"東急電鉄": "data/Japan/Tokyu/", "小田急電鉄": "data/Japan/Odakyu/", "箱根登山鉄道": "data/Japan/Odakyu/",
             "東武鉄道": "data/Japan/Tobu/", "西武鉄道": "data/Japan/Seibu/"}

    def __init__(self, schedule):
        path = RAW_DIR / "raw_through.json"
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.stops = {k.split("|")[1]: v for k, v in raw.items() if k.startswith(schedule + "|")}

    def part(self, ids, border, way, at):
        """邊界站以外的停靠 [[站名, 到, 發]]（含邊界站）；at＝Metro 端在邊界站的時刻。None＝沒有資料或對不上"""
        stops = next((self.stops[i] for i in ids if i in self.stops), [])
        i = next((k for k, s in enumerate(stops) if s[0] == border), None)
        if i is None:
            return None
        part = [[re.sub(r"〔.*?〕", "", n), a if a is not None else d, d if d is not None else a]
                for n, a, d in (stops[i:] if way == "out" else stops[:i + 1])]
        if len(part) < 2 or abs(part[0 if way == "out" else -1][2 if way == "in" else 1] - at) > 3:
            return None
        return part

    def segments(self, op, border, border_id, way, at):
        """way："out"＝開進東急、"in"＝從東急開來。→ 段的清單；None＝沒有資料或對不上"""
        part = self.part((op,), border, way, at)
        if part is None:
            return None
        cut = next((k for k, s in enumerate(part) if s[0] in self.NEXT and 0 < k < len(part) - 1), None)
        far = self.NEXT[part[cut][0]] if cut is not None else None
        if cut is None:
            pieces = [("東急電鉄", part)]
        elif way == "out":
            pieces = [("東急電鉄", part[:cut + 1]), (far, part[cut:])]
        else:
            pieces = [(far, part[:cut + 1]), ("東急電鉄", part[cut:])]
        return self.build(pieces, border, border_id)

    def other(self, ids, company, border, border_id, way, at):
        """東急以外的公司：邊界站以外整段都是這家。"""
        part = self.part(ids, border, way, at)
        return part and self.build([(company, part)], border, border_id)

    def build(self, pieces, border, border_id):
        out = []
        for name, p in pieces:
            seg = {"id": f"other_{name}", "s": [border_id if n == border else n for n, _, _ in p],
                   "t": [x for _, a, d in p for x in (a, d)], "v": [0] + [1] * (len(p) - 2) + [3],
                   "is_other": True, "system_name": name}
            if name in self.PATHS:
                seg["system_path"] = self.PATHS[name]
            out.append(seg)
        return out


# 線 → 與東急的邊界站
TOKYU = {"N": "目黒", "I": "目黒", "Z": "渋谷", "F": "渋谷", "Y": "渋谷"}


def tokyu_ends(data, tr):
    """→ [(方向, 列車 id, 要查的那一站)]；"out"＝開進東急，"in"＝從東急開來"""
    first, last = tr["stops"][0], tr["stops"][-1]
    out = []
    border = TOKYU.get(letter(last[2]))
    if border and last[1] != border and data.end_station(tr) == border and last[5] != border:
        out.append(("out", tr["last_id"], last))
    border = TOKYU.get(letter(first[2]))
    if border and first[1] == border and not tr["origin"]:
        out.append(("in", tr["id"], first))
    return out


# (線, 邊界站) → 另一側的公司（東急、都営、JR 各有專門的處理）
OTHER = {("H", "北千住"): "東武鉄道", ("Z", "押上"): "東武鉄道", ("C", "代々木上原"): "小田急電鉄",
         ("T", "西船橋"): "東葉高速鉄道", ("N", "赤羽岩淵"): "埼玉高速鉄道", ("Y", "和光市"): "東武鉄道",
         ("F", "和光市"): "東武鉄道", ("Y", "小竹向原"): "西武鉄道", ("F", "小竹向原"): "西武鉄道"}
JR_DEST = {"津田沼", "千葉", "幕張", "稲毛", "船橋"}      # 東西線在西船橋開進 JR 的行先


def other_ends(data, tr):
    """直通 OTHER 各公司的列車 → [(方向, 列車 id, 邊界站那一筆, 公司)]"""
    first, last = tr["stops"][0], tr["stops"][-1]
    own = {n for seg in data.seg.values() for n in seg}
    out = []
    company = OTHER.get((letter(last[2]), data.end_station(tr)))
    if company and last[5] not in own and not (company == "東葉高速鉄道" and last[5] in JR_DEST):
        out.append(("out", tr["last_id"], last, company))
    company = OTHER.get((letter(first[2]), first[1]))
    if company and not tr["origin"]:
        out.append(("in", tr["id"], first, company))
    return out


class Data:
    def __init__(self):
        self.topo = json.loads((JSON_DIR / "topology.json").read_text(encoding="utf-8"))
        self.seg = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in self.topo["segments"]}
        self.raw = json.loads((RAW_DIR / "raw_timetable.json").read_text(encoding="utf-8"))
        self.seibu = {clean(o[5]) for r in self.raw if r["code"] == "F06"
                      for b in r["boards"] if b["company"] not in (METRO, TOEI, 120, 123) for o in b["ops"]}

    def fragments(self):
        """→ {schedule: [{no, id, dir, stops:[(分, 站名, 站號, 種別, 列車名, 行先)]}]}"""
        base = {}
        for r in self.raw:
            for b in r["boards"]:
                for o in b["ops"]:
                    base[b["schedule"]] = min(base.get(b["schedule"], "9"), o[2][:10])
        frag = {}
        for r in self.raw:
            mita = r["code"][0] == "I"
            for b in r["boards"]:
                if b["company"] != (TOEI if mita else METRO) or (mita and b["dir"][0] != "0"):
                    continue
                for op in b["ops"]:
                    t = int(op[2][11:13]) * 60 + int(op[2][14:16]) + (1440 if op[2][:10] > base[b["schedule"]] else 0)
                    f = frag.setdefault((b["schedule"], op[0]), {"no": op[1], "id": op[0], "dir": b["dir"][0][-1], "origin": 0, "stops": {}})
                    f["origin"] |= op[6]      # 本站始發（否則是他社直通進來的）
                    # 和光市〜小竹向原 的車同時列在 Y、F 兩個站號，只留一筆
                    f["stops"].setdefault((t, clean(r["name"])), (t, clean(r["name"]), r["code"], re.sub(r"\d+号$", "", op[3]) or LOCAL, op[4], clean(op[5])))
        out = defaultdict(list)
        for (sch, _), f in frag.items():
            f["stops"] = sorted(f["stops"].values())
            if f["stops"][0][2][0] == "I" and len(f["stops"]) == 1:
                continue      # 白金高輪始發往三田線，沒有行駛 Metro 區間
            out[sch].append(f)
        return out

    @staticmethod
    def join(frags):
        """同番号、時刻相接的段接成一班車。"""
        by_no = defaultdict(list)
        for f in frags:
            by_no[family(f["stops"][0][2]), f["no"], f["dir"]].append(f)
        trains, joined = [], 0
        for group in by_no.values():
            group.sort(key=lambda f: f["stops"][0][0])
            cur = None
            for f in group:
                if cur and 0 <= f["stops"][0][0] - cur["stops"][-1][0] <= MERGE_GAP \
                        and f["stops"][0][1] not in {s[1] for s in cur["stops"]}:
                    cur["stops"] += f["stops"]
                    cur["last_id"] = f["id"]
                    joined += 1
                else:
                    cur = dict(f, stops=list(f["stops"]), last_id=f["id"])
                    trains.append(cur)
        # 途中折返：方向與番号的 A/B 都換掉，後半段從折返站開始但標示為非始發
        before = defaultdict(list)
        for t in trains:
            before[family(t["stops"][0][2]), digits(t["no"]), t["dir"], t["stops"][-1][5]].append(t)
        for t in list(trains):
            first = t["stops"][0]
            if t["origin"] or not t["no"][1:].isdigit():
                continue
            hit = [p for p in before[family(first[2]), digits(t["no"]), "10"[int(t["dir"])], t["stops"][-1][5]]
                   if 0 <= first[0] - p["stops"][-1][0] <= MERGE_GAP
                   and not {s[1] for s in p["stops"]} & {s[1] for s in t["stops"]}]
            if len(hit) == 1:
                hit[0]["stops"] += t["stops"]
                hit[0]["last_id"] = t["last_id"]
                hit[0]["turn"] = first[1]
                trains.remove(t)
                joined += 1
        return trains, joined

    def end_station(self, tr):
        """最後一筆發車之後還要到達的站；None＝無法判斷。"""
        _, name, code, _, _, dest = tr["stops"][-1]
        line, d = letter(code), tr["dir"]
        names = {n for s in SEGS[line] for n in self.seg[s]}
        if dest in names and dest not in {s[1] for s in tr["stops"]}:
            return dest
        if line in "FY" and d == "1":
            end = "小竹向原" if dest in self.seibu else "和光市"
        else:
            end = BORDER.get((line, d))
        return end

    @staticmethod
    def local_run(trains, runs, a, end):
        """a 發車 → end 到達的一般行駛分鐘（其他有停靠的車的中位數）。邊界站不停車、抽查不到的特急用。"""
        vals = []
        for tr in trains:
            at = {s[1]: s[0] for s in tr["stops"]}
            _, last, _, kind, _, _ = tr["stops"][-1]
            if a in at and end in at and at[end] > at[a]:
                vals.append(at[end] - at[a])
            elif a in at and f"{last}|{end}|{kind}" in runs:
                vals.append(at[last] - at[a] + runs[f"{last}|{end}|{kind}"])
        return sorted(vals)[len(vals) // 2] if vals else None

    def seg_of(self, a, b, line):
        for s in SEGS[line]:
            if a in self.seg[s] and b in self.seg[s]:
                return s
        return None

    def cut(self, stops, arrive):
        """[(發車, 站名, 線)] → 依 segment 切段；arrive：{站名: 到達}，沒列的站視同發車"""
        segments = []
        for i, ((t1, a, line), (t2, b, _)) in enumerate(zip(stops, stops[1:])):
            seg = self.seg_of(a, b, line) or self.seg_of(a, b, stops[i + 1][2])
            if seg is None:     # 跨段（跳站通過 小竹向原 等）→ 交給 PassInterpolator 找路
                seg = next(s for s in SEGS[line] if a in self.seg[s])
                nxt = next(s for s in SEGS[line] if b in self.seg[s])
                if not segments or segments[-1]["id"] != seg:
                    segments.append({"id": seg, "s": [self.seg[seg][a]], "t": [t1, t1], "v": [1]})
                segments.append({"id": nxt, "s": [self.seg[nxt][b]], "t": [t2, t2], "v": [1]})
                continue
            if not segments or segments[-1]["id"] != seg or segments[-1]["s"][-1] != self.seg[seg][a]:
                segments.append({"id": seg, "s": [self.seg[seg][a]], "t": [arrive.get(a, t1), t1], "v": [1]})
            segments[-1]["s"].append(self.seg[seg][b])
            segments[-1]["t"] += [arrive.get(b, t2), t2]
            segments[-1]["v"].append(1)
        return segments


class Limited:
    """座席指定列車：raw_limited.json 的整班車 → 班表格式。

    邊界站（北千住、代々木上原、小竹向原）不停車 → 以一般列車的行駛分鐘推算通過時刻，兩側的段都標 v=2。
    他社還沒收錄的沒有 system_path（面板只列站名時刻）。
    """
    LINE = {"THライナー": ("H", "北千住", "東武鉄道"), "特急ロマンスカー": ("C", "代々木上原", "小田急電鉄"),
            "S-TRAIN": ("F", "小竹向原", "西武鉄道")}
    NEXT = {"小田原": "箱根登山鉄道", "横浜": "横浜高速鉄道"}      # 到這站為止換下一家公司

    def __init__(self, data, schedule):
        self.data = data
        self.raw = json.loads((RAW_DIR / "raw_limited.json").read_text(encoding="utf-8"))[schedule]
        self.ids = {r["id"] for r in self.raw if r["id"]}

    def outside(self, part, company, border_id, border):
        """他社區間 [(站名, 到, 發)]（含邊界站）→ is_other 段，途中換公司的切開"""
        out = []
        order = part if part[0][0] == border else part[::-1]      # 由邊界往外走
        cur = [order[0]]
        for i, s in enumerate(order[1:], 1):
            cur.append(s)
            if s[0] in self.NEXT and i < len(order) - 1 or i == len(order) - 1:
                p = cur if order is part else cur[::-1]
                seg = {"id": f"other_{company}", "s": [border_id if n == border else n for n, _, _ in p],
                       "t": [x for _, a, d in p for x in (a, d)], "v": [0] + [1] * (len(p) - 2) + [3],
                       "is_other": True, "system_name": company}
                if company in TokyuThrough.PATHS:
                    seg["system_path"] = TokyuThrough.PATHS[company]
                out.append(seg)
                company, cur = self.NEXT.get(s[0]), [s]
        return out if order is part else out[::-1]

    def trains(self, trains, runs, ip):
        for r in self.raw:
            line, border, company = self.LINE[r["type"]]
            own = {n for s in SEGS[line] for n in self.data.seg[s]}
            stops = [(n, a if a is not None else d, d if d is not None else a) for n, a, d in r["stops"]]
            for i in range(1, len(stops)):      # 跨夜
                assert stops[i][1] >= stops[i - 1][2], r
            idx = [i for i, s in enumerate(stops) if s[0] in own]
            i, j = idx[0], idx[-1]
            assert idx == list(range(i, j + 1)), r
            before, mid, after = stops[:i], stops[i:j + 1], stops[j + 1:]
            passed = []
            if before and mid[0][0] != "渋谷":
                t = mid[0][2] - self.data.local_run(trains, runs, border, mid[0][0])
                mid.insert(0, (border, t, t))
                passed.append(0)
            if after and mid[-1][0] != "渋谷":
                t = mid[-1][2] + self.data.local_run(trains, runs, mid[-1][0], border)
                mid.append((border, t, t))
                passed.append(-1)
            segs = self.data.cut([(d, n, line) for n, _, d in mid], {n: a for n, a, _ in mid})
            for g in segs:
                g["v"][0], g["v"][-1] = 0, 3
            train = {"no": r["no"], "fam": family(line), "type": r["type"], "segments": segs}
            ip.process_train(train)
            head, tail = [], []
            for part, seg, k, out in ((before + mid[:1], train["segments"][0], 0, head), (mid[-1:] + after, train["segments"][-1], -1, tail)):
                if len(part) < 2:
                    continue
                b = mid[k][0]
                out += self.outside(part, "東急電鉄" if b == "渋谷" else company, seg["s"][k], b)
                if k in passed:
                    seg["v"][k] = 2
                    if k == 0:
                        out[-1]["v"][-1] = 2
                    else:
                        out[0]["v"][0] = 2
                    lim = part[-2][2] <= part[-1][1] if k == 0 else part[0][2] <= part[1][1]
                    assert lim, ("推算的通過時刻不合理", r)
            train["segments"] = head + train["segments"] + tail
            yield train


def main():
    data = Data()
    runs = json.loads((RAW_DIR / "raw_arrivals.json").read_text(encoding="utf-8"))
    ip = PassInterpolator(data.topo)
    out_dir = JSON_DIR / "timetable"
    out_dir.mkdir(exist_ok=True)
    problems = Counter()
    for sch, frags in data.fragments().items():
        trains, joined = data.join(frags)
        jr, mita, tokyu = Neighbour("JR_East", sch), MitaThrough(sch), TokyuThrough(sch)
        through = Counter()
        result, types, guessed = [], Counter(), Counter()
        limited = Limited(data, sch)
        for train in limited.trains(trains, runs, ip):
            result.append(train)
            types[train["type"]] += 1
        for tr in trains:
            if tr["id"] in limited.ids:
                continue
            if tr["stops"][0][3] in LIMITED:
                problems["raw_limited.json 沒有這班，重跑 limited.py", tr["no"], sch] += 1
            stops = [(s[0], s[1], letter(s[2])) for s in tr["stops"]]
            end = data.end_station(tr)
            kinds = [s[3] for s in tr["stops"]]
            typ = next((k for k in kinds if k != LOCAL), LOCAL)
            if end is None:
                problems["無法判斷終點", tr["stops"][-1][1], tr["stops"][-1][5]] += 1
            elif end != stops[-1][1]:
                run = runs.get(f"{stops[-1][1]}|{end}|{kinds[-1]}")
                if run is None:
                    run = data.local_run(trains, runs, stops[-1][1], end)
                    if run is not None:
                        guessed[stops[-1][1], end, typ, run] += 1
                if run is None:
                    problems["缺行駛分鐘", stops[-1][1], end, kinds[-1]] += 1
                else:
                    stops.append((stops[-1][0] + run, end, stops[-1][2]))
            if len(stops) < 2:
                problems["只有一站", stops[0][1]] += 1
                continue
            # 折返站有停留：到達＝前一站發車＋一般行駛分鐘（其餘中間站沒有到達時刻，視同發車）
            arrive = {}
            if "turn" in tr:
                i = [s[1] for s in stops].index(tr["turn"])
                run = data.local_run(trains, runs, stops[i - 1][1], tr["turn"])
                if run is not None:
                    arrive[tr["turn"]] = min(stops[i - 1][0] + run, stops[i][0])
                through[f"{tr['turn']} 折返", True] += 1
            segments = data.cut(stops, arrive)
            for g in segments:
                g["v"][0], g["v"][-1] = 0, 3
            train = {"no": tr["no"], "fam": family(tr["stops"][0][2]), "type": typ, "segments": segments}
            ip.process_train(train)
            jr_done = set()
            for way, segs in jr_ends(jr, tr, stops, train):
                border = stops[-1 if way == "out" else 0][1]
                if segs or border != "西船橋":
                    through[f"JR {border} {way}", bool(segs)] += 1
                if segs:
                    jr_done.add(way)
                    if way == "out":
                        train["segments"] += segs
                    else:
                        train["segments"][:0] = segs
            got = mita.attach(train, tr["no"], stops, data.seg["namboku"][mita.BORDER])
            if got is not None:
                through["三田線", got] += 1
            ends = [(way, op, None) for way, op, _ in tokyu_ends(data, tr)]
            ends += [(way, (tr["id"], tr["last_id"]), company) for way, _, _, company in other_ends(data, tr) if way not in jr_done]
            for way, op, company in ends:
                t, border, _ = stops[-1 if way == "out" else 0]
                border_id = train["segments"][-1 if way == "out" else 0]["s"][-1 if way == "out" else 0]
                segs = (tokyu.other(op, company, border, border_id, way, t) if company
                        else tokyu.segments(op, border, border_id, way, t))
                through[f"{company or '東急'} {border} {way}", bool(segs)] += 1
                if not segs:
                    continue
                # 邊界站改用實際的到發時刻（原本的到達是推算的）
                if way == "out":
                    own = train["segments"][-1]["t"]
                    own[-2:] = [max(x, own[-3]) for x in segs[0]["t"][:2]]
                    train["segments"] += segs
                else:
                    own = train["segments"][0]["t"]
                    own[:2] = [min(x, own[2]) for x in segs[-1]["t"][-2:]]
                    train["segments"][:0] = segs
            result.append(train)
            types[typ] += 1
        count = Counter(t["no"] for t in result)
        for t in result:          # 番号重複者加「|線」後綴，前端只顯示 | 之前
            fam = t.pop("fam")
            if count[t["no"]] > 1:
                t["no"] += f"|{fam}"
        result.sort(key=lambda t: t["segments"][0]["t"][0])
        path = out_dir / f"timetable_{sch}.json"
        path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("  直通他社（是否配到）：", dict(through))
        print("  推算到達時刻：", dict(guessed))
        dup = sum(n - 1 for n in Counter(t["no"] for t in result).values())
        print(f"{sch}: {len(result)} 班（接回 {joined} 段，番号重複 {dup}）{dict(types)}")
    for k, n in problems.most_common(40):
        print("  ⚠️", k, n)
    ip.report() if hasattr(ip, "report") else None


if __name__ == "__main__":
    main()
