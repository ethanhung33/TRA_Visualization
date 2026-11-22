#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — raw_timetable.json（駅探）→ 前端格式

輸入：json/raw_timetable.json  {"weekday":[...], "holiday":[...]}
輸出：json/timetable/timetable_weekday.json、timetable_holiday.json

派段 / is_other / 撞號處理沿用 JR_East/script/convert_timetable.py 的作法
（見該系統 CLAUDE.md），差異：
- 駅探一班車一頁、無「直通」欄位 → 不產生 coupled_with。
- 同一實體班次會從多條線的站頁各被發現一次（tx 前綴依路線不同）→ 以
  (列車番号, 首站, 首站発) 去重。
- 駅探的種別欄對特急只寫愛称（しなの、ひだ）→ 補成「特急しなの」。

用法：py data/Japan/JR_Central/script/convert_timetable.py
"""
import re
import sys
import json
import unicodedata
from datetime import date, timedelta
from pathlib import Path
from collections import defaultdict, Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).parent))
from station_name import clean_station_name   # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from interpolate_passes import PassInterpolator   # noqa: E402

JSON_DIR = Path(__file__).parent.parent / "json"
OUT_DIR = JSON_DIR / "timetable"

# 駅探的種別欄：這些是通用種別，其餘（しなの・ひだ・南紀…）是特急愛称
GENERIC_TYPES = {"普通", "快速", "区間快速", "新快速", "特別快速", "ホームライナー",
                 "快速みえ", "臨時", "急行"}
SKIP_TYPES = {"のぞみ", "ひかり", "こだま"}   # 新幹線另有系統

# 他社直通區間的站 → operator（未收錄者歸「他社線」）
OTHER_OPERATORS = {
    "JR東日本": {"東京", "品川", "新橋", "川崎", "横浜", "大船", "藤沢", "茅ケ崎", "平塚",
                "小田原", "湯河原", "真鶴", "根府川", "早川", "鴨宮", "二宮", "大磯",
                "岡谷", "川岸", "上諏訪", "下諏訪", "茅野", "みどり湖", "松本", "南松本",
                "平田", "村井", "広丘", "篠ノ井", "明科", "長野", "聖高原", "白馬",
                "信濃大町", "穂高", "豊科", "小淵沢", "新宿", "八王子", "立川",
                "辻堂", "戸塚", "上野", "尾久", "赤羽", "浦和", "さいたま新都心", "大宮",
                "土呂", "東大宮", "蓮田", "白岡", "新白岡", "久喜", "東鷲宮", "栗橋", "古河",
                "野木", "間々田", "小山", "小金井", "田沢", "西条", "坂北", "冠着", "姨捨",
                "稲荷山", "今井", "川中島", "安茂里", "宇都宮", "雀宮", "自治医大", "石橋"},
    "JR西日本": {"大阪", "新大阪", "京都", "草津", "彦根", "南彦根", "長浜", "敦賀",
                "近江八幡", "野洲", "守山", "加茂", "柘植", "関", "伊賀上野", "新宮",
                "紀伊勝浦", "白浜", "富山", "越中八尾", "速星", "西富山", "婦中鵜坂",
                "笹津", "楡原", "東八尾", "千里", "金沢", "福井", "姫路", "岡山",
                "倉敷", "備中高梁", "新見", "米子", "安来", "松江", "出雲市", "高松", "坂出",
                "宇多津", "児島", "三ノ宮", "神戸", "加古川", "相生", "鳥取", "津山"},
    "伊豆箱根鉄道": {"三島田町", "大場", "伊豆長岡", "大仁", "修善寺", "三島広小路",
                   "三島二日町", "伊豆仁田", "原木", "韮山", "田京", "牧之郷"},
    "小田急電鉄": {"秦野", "本厚木", "相模大野", "新百合ケ丘", "町田", "新松田", "開成"},
    "愛知環状鉄道": {"中水野", "瀬戸市", "瀬戸口", "山口", "八草", "篠原", "保見",
                   "貝津", "四郷", "新豊田", "三河豊田", "岡崎", "北岡崎", "大門"},
    "伊勢鉄道": {"河原田", "鈴鹿", "中瀬古", "伊勢上野", "玉垣", "鈴鹿サーキット稲生",
                "徳田", "中野", "河芸", "東一身田"},
    "あいの風とやま鉄道": {"高岡"},
}
STATION_TO_OPERATOR = {st: op for op, sts in OTHER_OPERATORS.items() for st in sts}


TODAY = date.today()


HORIZON = 200    # 「〜までの土曜・休日」等條件式展開到今天起幾天


def _ymd(mon, d):
    """月份推年：比今天早兩個月以上的月份視為明年（11 月爬到「2月」→ 隔年）。"""
    year = TODAY.year if mon >= TODAY.month - 2 else TODAY.year + 1
    try:
        return date(year, mon, d)
    except ValueError:
        return None


def _explicit(text):
    """「11月2・20〜22日・12月29日〜1月2・8〜10日」→ date 集合（〜 可跨月）。"""
    out, mon, prev = set(), None, None
    tok = re.finditer(r"(\d{1,2})月|(\d{1,2})日?\s*[~～〜]\s*(?:(\d{1,2})月)?(\d{1,2})|(\d{1,2})", text)
    for m in tok:
        if m.group(1):
            mon = int(m.group(1))
        elif m.group(2) and mon:
            d0 = _ymd(mon, int(m.group(2)))
            if m.group(3):
                mon = int(m.group(3))
            d1 = _ymd(mon, int(m.group(4)))
            if d0 and d1 and d1 < d0:          # 跨年（12月29日〜1月2日）
                d1 = date(d0.year + (d1.month < d0.month), d1.month, d1.day)
            while d0 and d1 and d0 <= d1:
                out.add(d0)
                d0 += timedelta(days=1)
        elif m.group(5) and mon:
            x = _ymd(mon, int(m.group(5)))
            if x:
                out.add(x)
    return out


def _weekday_set(spec):
    """「金・土曜」「土曜・休日」「平日」→ Python weekday 集合（休日僅以週日近似，不含國定假日）。"""
    s = set()
    for ch, wd in (("月", 0), ("火", 1), ("水", 2), ("木", 3), ("金", 4), ("土", 5)):
        if ch in spec:
            s.add(wd)
    if "休日" in spec or "日曜" in spec:
        s.add(6)
    if "平日" in spec:
        s |= {0, 1, 2, 3, 4}
    return s


def _clause_dates(cl):
    days = [TODAY + timedelta(days=i) for i in range(HORIZON)]
    # 「X月Y日までの土曜・休日」
    m = re.match(r"(\d{1,2})月(\d{1,2})日までの(.+)$", cl)
    if m:
        end, wds = _ymd(int(m.group(1)), int(m.group(2))), _weekday_set(m.group(3))
        return {d for d in days if end and d <= end and d.weekday() in wds}
    # 「…の毎日」/「2月6〜28日の土曜・休日」
    m = re.match(r"(.+?)の(毎日|.*(?:曜|休日|平日).*)$", cl)
    if m:
        ds = _explicit(m.group(1))
        if m.group(2) != "毎日":
            wds = _weekday_set(m.group(2))
            ds = {d for d in ds if d.weekday() in wds}
        return ds
    return _explicit(cl)


def parse_dates(text):
    t = unicodedata.normalize("NFKC", text)
    t = re.sub(r"(運転|運休)$", "", t)
    out = set()
    for cl in t.split("と"):
        out |= _clause_dates(cl.strip())
    return sorted(d.isoformat() for d in out)


def classify_operation(opday):
    """→ (kind, dates)。kind: daily / weekday / weekend / irregular（特定日運轉）/ except（特定日運休）。"""
    t = unicodedata.normalize("NFKC", opday or "").strip()
    if not t:
        return "daily", []
    if re.fullmatch(r"(土曜・?休日|土休日)運転", t):
        return "weekend", []
    if t == "平日運転":
        return "weekday", []
    if t.endswith("運休"):
        return "except", parse_dates(t)
    return "irregular", parse_dates(t)


def to_stops(raw_stops):
    """[[name, arr, dep]] → [{sta, arr, dep}]，補缺時刻並處理跨夜（+1440）。"""
    out, prev, off = [], None, 0
    for name, arr, dep in raw_stops:
        arr = dep if arr is None else arr
        dep = arr if dep is None else dep
        if arr is None:
            continue
        a, d = arr + off, dep + off
        if prev is not None and a < prev - 600:
            off += 1440
            a += 1440
            d += 1440
        if d < a - 600:
            d += 1440
        prev = d
        out.append({"sta": clean_station_name(name), "arr": a, "dep": d})
    return out


def build_segment_index(topo):
    name2segs = defaultdict(set)
    seg_order = {}
    for seg in topo["segments"]:
        idx = {}
        for i, st in enumerate(seg["stations"]):
            name2segs[st["name"]].add(seg["id"])
            idx[st["name"]] = i
        seg_order[seg["id"]] = idx
    return name2segs, seg_order


def assign_segments(stops, name2segs, seg_order):
    cand = [name2segs.get(s["sta"], set()) for s in stops]
    runs, i, n = [], 0, len(stops)
    while i < n - 1:
        common = cand[i] & cand[i + 1]
        if not common:
            i += 1
            continue

        def reach(seg):
            j = i + 1
            while j + 1 < n and seg in cand[j + 1]:
                j += 1
            return j

        best = max(sorted(common),
                   key=lambda s: (reach(s),
                                  -abs(seg_order[s][stops[i]["sta"]]
                                       - seg_order[s][stops[i + 1]["sta"]])))
        j = reach(best)
        runs.append((best, stops[i:j + 1]))
        i = j
    return runs


def other_segments(stops, name2id):
    """連續落在拓樸外的停靠 → is_other 段；頭尾境界站用本系統拓樸 id。"""
    out, n, i = [], len(stops), 0
    while i < n:
        if stops[i]["sta"] in name2id:
            i += 1
            continue
        j = i
        while j + 1 < n and stops[j + 1]["sta"] not in name2id:
            j += 1
        lo = i - 1 if i > 0 else i
        hi = j + 1 if j + 1 < n else j
        block = stops[lo:hi + 1]
        ops = Counter(STATION_TO_OPERATOR.get(s["sta"], "") for s in block
                      if s["sta"] not in name2id)
        ops.pop("", None)
        op = ops.most_common(1)[0][0] if ops else "他社線"
        s_list, t_list, v_list = [], [], []
        for k, x in enumerate(block):
            s_list.append(x.get("_sid") or name2id.get(x["sta"]) or x["sta"])
            t_list.extend([x["arr"], x["dep"]])
            v_list.append(0 if k == 0 else (3 if k == len(block) - 1 else 1))
        seg = {"id": f"other_{op}", "s": s_list, "t": t_list, "v": v_list,
               "is_other": True, "system_name": op}
        if op == "JR東日本":
            seg["system_path"] = "data/Japan/JR_East/"
        elif op == "JR西日本":
            seg["system_path"] = "data/Japan/JR_West/"
        out.append(seg)
        i = j + 1
    return out


def uniquify(out):
    """列車番号撞號（不同區域同號）→ `號碼|首站id`，前端只顯示 | 之前。"""
    groups = defaultdict(list)
    for it in out:
        groups[it["no"]].append(it)
    n = 0
    for no, items in groups.items():
        if len(items) == 1:
            continue
        n += 1
        seen = Counter()
        for it in items:
            own = [s for s in it["segments"] if not s.get("is_other")]
            first = min(own, key=lambda s: s["t"][0])
            k = f"{no}|{first['s'][0]}"
            seen[k] += 1
            it["no"] = k if seen[k] == 1 else f"{k}_{int(first['t'][0])}"
    return n


def label_of(t):
    typ = (t["type"] or "普通").strip()
    if typ in GENERIC_TYPES:
        return typ
    if typ.startswith("ホームライナー"):
        return "ホームライナー"
    if typ == "みえ":
        return "快速みえ"
    if typ.startswith(("快速", "寝台特急", "急行")):
        return typ
    return typ if typ.startswith("特急") else f"特急{typ}"


def convert(raw, topo, name2id, seg_name2id, name2segs, seg_order, ip, report):
    seen, out = set(), []
    for t in raw:
        if t["type"] in SKIP_TYPES:
            continue
        stops = to_stops(t["stops"])
        if len(stops) < 2:
            continue
        key = (t["no"], stops[0]["sta"], stops[0]["dep"])
        if key in seen:
            continue
        seen.add(key)

        runs = assign_segments(stops, name2segs, seg_order)
        if not runs:
            report["no_segment"] += 1
            continue
        segments = []
        for seg_id, sub in runs:
            s_list = [seg_name2id[seg_id][x["sta"]] for x in sub]
            for x, sid in zip(sub, s_list):
                x["_sid"] = sid
            t_list = [v for x in sub for v in (x["arr"], x["dep"])]
            v_list = [0 if k == 0 else (3 if k == len(sub) - 1 else 1) for k in range(len(sub))]
            segments.append({"id": seg_id, "s": s_list, "t": t_list, "v": v_list})
        covered = {id(x) for _, sub in runs for x in sub}
        for x in stops:
            if id(x) not in covered and x["sta"] in name2id:
                sg = sorted(name2segs[x["sta"]])[0]
                segments.append({"id": sg, "s": [seg_name2id[sg][x["sta"]]],
                                 "t": [x["arr"], x["dep"]], "v": [1]})
        segments.extend(other_segments(stops, name2id))
        for x in stops:
            if x["sta"] not in name2id:
                report["drop:" + x["sta"]] += 1
        item = {"no": t["no"], "type": label_of(t), "segments": segments}
        op, dates = classify_operation(t.get("opday"))
        if op == "irregular" and dates:
            item["operation"], item["dates"] = "irregular", dates
            report["irregular"] += 1
        elif op == "except" and dates:
            item["exclude_dates"] = dates
            report["except"] += 1
        elif op in ("irregular", "except"):
            report["irregular_nodate:" + t["opday"]] += 1
        ip.process_train(item)
        out.append(item)
    report["dup_collisions"] += uniquify(out)
    return out


def main():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    raw = json.load(open(JSON_DIR / "raw_timetable.json", encoding="utf-8"))
    seg_name2id = {seg["id"]: {st["name"]: st["id"] for st in seg["stations"]}
                   for seg in topo["segments"]}
    name2id = {}
    for seg in topo["segments"]:
        for st in seg["stations"]:
            name2id.setdefault(st["name"], st["id"])
    name2segs, seg_order = build_segment_index(topo)
    ip = PassInterpolator(topo)
    report = Counter()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fname = {"weekday": "timetable_weekday.json", "holiday": "timetable_holiday.json"}
    outs = {day: convert(trains, topo, name2id, seg_name2id, name2segs, seg_order, ip, report)
            for day, trains in raw.items()}
    # 特定日運轉的車兩檔都放：國定假日在週間（11/3、11/23）時前端讀休日檔，但週六臨時車
    # 只會出現在休日清單、平日臨時車只在平日清單 → 兩邊互補，由 dates 決定哪天顯示。
    def key(it):
        own = [s for s in it["segments"] if not s.get("is_other")]
        return (it["no"].split("|")[0], own[0]["s"][0], own[0]["t"][1])
    for a, b in (("weekday", "holiday"), ("holiday", "weekday")):
        have = {key(i) for i in outs[b]}
        extra = [i for i in outs[a] if i.get("operation") == "irregular" and key(i) not in have]
        outs[b].extend(extra)
        report["copied_" + b] += len(extra)
    for day, out in outs.items():
        uniquify(out)
        with open(OUT_DIR / fname[day], "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
        print(f"📄 {fname[day]}: {len(out)} 班（raw {len(raw[day])}，含另一檔補入的特定日車 "
              f"{report['copied_' + day]}）｜種別 {dict(Counter(i['type'] for i in out).most_common())}")

    print(f"🧭 內插通過站 {ip.stats['pass_added']}（跨段找路 {ip.stats['cross_seg']} 種）")
    if ip.implausible:
        print(f"   ⚠️ 隱含速度過高放棄：{[f'{a}→{b}' for a, b in ip.implausible][:30]}")
    if ip.unreachable:
        print(f"   ⚠️ 無路可通：{list(ip.unreachable)[:30]}")
    print(f"📅 特定日運轉 {report['irregular']} 班、特定日運休 {report['except']} 班；無法解析日期："
          f"{[k[17:] for k in report if k.startswith('irregular_nodate:')][:10]}")
    print(f"🔢 撞號列車番号 {report['dup_collisions']}｜無本系統段 {report['no_segment']} 班")
    drops = Counter({k[5:]: v for k, v in report.items() if k.startswith("drop:")})
    unknown = [(n, c) for n, c in drops.most_common() if n not in STATION_TO_OPERATOR]
    print(f"⚠️ 拓樸外站 {len(drops)} 種；未歸屬 operator 的前 40：{unknown[:40]}")


if __name__ == "__main__":
    main()
