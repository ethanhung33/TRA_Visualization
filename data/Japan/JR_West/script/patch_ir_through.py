#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_ir_through.py — 補上七尾線列車在 IRいしかわ鉄道 區間（金沢–津幡）的停靠

JR 西日本的原始資料（data_new.json）只有 JR 區間：七尾線列車在津幡就斷掉，
特急能登かがり火（金沢發著、津幡不停）更是看起來從羽咋出發。
駅探的七尾線各站清單有這些車的全程（json/raw_nanao_ekitan.json，`--fetch` 重爬；
只掃 IR 各站不夠：上行能登かがり火在 IR 區間只停終點金沢，不會出現在任何 IR 站的發車清單），
以「車次（| 之前）＋ 某個七尾線停靠站的時刻相同」配對，把 IR 區間包成 is_other 段
（境界站用 JR 拓樸 id）。前端在底部資訊面板列出 IR 區間停靠。

另外補上**現行的觀光列車**（`append_tourist`）：data_new.json 是上半年的資料，花嫁のれん・べるもんた
都標 valid_until 2026-06-28 而不再顯示；改從駅探（七尾線＋城端線＋氷見線，json/raw_*_ekitan.json）取
現行班次與運転日，以 irregular＋dates 加進兩個檔（標 `source: "ekitan"`，重跑時先移除再加，冪等）。

需在 convert_jrwest.py 之後執行（會改寫 timetable_weekday/holiday.json）：
    py data/Japan/JR_West/script/convert_jrwest.py
    py data/Japan/JR_West/script/patch_ir_through.py [--fetch]
"""
import sys
import json
import unicodedata
from pathlib import Path
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[4]
JSON_DIR = Path(__file__).parent.parent / "json"
RAW = JSON_DIR / "raw_nanao_ekitan.json"
NANAO_EKITAN = {"38400": "JR七尾線"}
RAW_JH = JSON_DIR / "raw_johana_himi_ekitan.json"
JH_EKITAN = {"37500": "JR城端線", "37200": "JR氷見線"}
TOURIST_SEGS = ("nanao_line", "johana_line", "himi_line")
# 駅探種別 → JR_West 既有的 type 標籤（沿用其 train_color）；不在此表的非普通車照 ekitan 預設規則
TOURIST_LABEL = {"花嫁のれん": "特急花嫁のれん",
                 "ベル・モンターニュ・エ・メール（べるもんた）": "快速ベル・モンターニュ・エ・メールべるもんた"}
REGULAR_TYPES = {"普通", "能登かがり火", "快速", "バス"}
SEG = "nanao_line"
# 區塊的他社站全屬哪家就標哪家；都不符就不補（避免誤標）
OPERATORS = [
    ({"system_name": "IR石川鐵道", "system_path": "data/Japan/IR_Ishikawa/"},
     {"金沢", "東金沢", "森本", "津幡"}),
    ({"system_name": "能登鐵道"},
     {"田鶴浜", "笠師保", "能登中島", "西岸", "能登鹿島", "穴水"}),
]


def norm(name):
    return unicodedata.normalize("NFKC", name).split("(")[0].strip()


def append_tourist(topo, fetch):
    """駅探的觀光列車（非 REGULAR_TYPES）→ JR_West 格式，加進 weekday/holiday 兩檔。"""
    sys.path.insert(0, str(ROOT / "tools"))
    import ekitan
    from interpolate_passes import PassInterpolator
    segs = [s for s in topo["segments"] if s["id"] in TOURIST_SEGS]
    if fetch or not RAW_JH.exists():
        names = {st["name"] for s in segs if s["id"] != "nanao_line" for st in s["stations"]}
        ekitan.scrape(JSON_DIR, JH_EKITAN, argv=[], names=names, out_name=RAW_JH.name)
    sub = {"operator_id": topo.get("operator_id"), "segments": segs}
    name2segs, seg_order = ekitan.build_segment_index(sub)
    seg_name2id = {s["id"]: {st["name"]: st["id"] for st in s["stations"]} for s in segs}
    ip = PassInterpolator(topo)
    items, seen = [], set()
    for path in (RAW, RAW_JH):
        for trains in json.load(open(path, encoding="utf-8")).values():
            for t in trains:
                if t["type"] in REGULAR_TYPES:
                    continue
                stops = ekitan.to_stops(t["stops"])
                key = (t["no"], stops[0]["sta"], stops[0]["dep"])
                if key in seen:
                    continue
                seen.add(key)
                runs = ekitan.assign_segments(stops, name2segs, seg_order)
                if not runs:
                    continue
                segments = []
                for sid, run in runs:
                    segments.append({"id": sid, "s": [seg_name2id[sid][x["sta"]] for x in run],
                                     "t": [v for x in run for v in (x["arr"], x["dep"])],
                                     "v": [0 if k == 0 else (3 if k == len(run) - 1 else 1) for k in range(len(run))]})
                label = TOURIST_LABEL.get(t["type"]) or ekitan.label_of(t)
                item = {"no": f"{t['no']}|{segments[0]['s'][0]}", "type": label,
                        "segments": segments, "source": "ekitan"}
                op, dates = ekitan.classify_operation(t.get("opday"))
                if op == "irregular" and dates:
                    item["operation"], item["dates"] = "irregular", dates
                elif op == "except" and dates:
                    item["exclude_dates"] = dates
                ip.process_train(item)
                items.append(item)
    for fn in ("timetable_weekday.json", "timetable_holiday.json"):
        path = JSON_DIR / "timetable" / fn
        data = [x for x in json.load(open(path, encoding="utf-8")) if x.get("source") != "ekitan"]
        is_hd = "holiday" in fn
        # 特定日運轉的車兩檔都放（週間國定假日讀休日檔）；其餘依平休日
        add = [x for x in items if x.get("operation") == "irregular" or is_hd]
        data.extend(json.loads(json.dumps(add)))
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        print(f"📄 {fn}: 補上現行觀光列車 {len(add)} 班 {sorted({x['type'] for x in add})}")


def main():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    append_tourist(topo, "--fetch" in sys.argv)
    seg = next(s for s in topo["segments"] if s["id"] == SEG)
    nanao_name2id = {st["name"]: st["id"] for st in seg["stations"]}
    id2name = {st["id"]: st["name"] for st in seg["stations"]}

    if "--fetch" in sys.argv or not RAW.exists():
        sys.path.insert(0, str(ROOT / "tools"))
        import ekitan
        ekitan.scrape(JSON_DIR, NANAO_EKITAN, argv=[], names=set(nanao_name2id), out_name=RAW.name)
    raw = json.load(open(RAW, encoding="utf-8"))
    # 境界站 津幡（七尾線段首站）與里程：不停津幡的車（能登かがり火）在此補通過點
    junction = seg["stations"][0]["name"]
    jr_km = {st["name"]: st["km"] for st in seg["stations"]}
    ir_topo = json.load(open(ROOT / "data/Japan/IR_Ishikawa/json/topology.json", encoding="utf-8"))
    ir_km = {st["name"]: st["km"] for s in ir_topo["segments"] for st in s["stations"]}
    by_no = defaultdict(list)
    for day in raw.values():
        for t in day:
            stops = [(norm(n), a if a is not None else d, d if d is not None else a)
                     for n, a, d in t["stops"]]
            by_no[t["no"]].append(stops)

    total = 0
    for fn in ("timetable_weekday.json", "timetable_holiday.json"):
        path = JSON_DIR / "timetable" / fn
        data = json.load(open(path, encoding="utf-8"))
        n = 0
        for t in data:
            segs = [s for s in t["segments"] if s["id"] == SEG]
            if not segs or any(s.get("is_other") and s.get("system_name") in
                               {o["system_name"] for o, _ in OPERATORS} for s in t["segments"]):
                continue
            jr = {id2name[sid]: (s["t"][2 * i], s["t"][2 * i + 1])
                  for s in segs for i, sid in enumerate(s["s"]) if sid in id2name}
            match = None
            for stops in by_no.get(t["no"].split("|")[0], []):
                if any(nm in jr and abs((jr[nm][1] or jr[nm][0]) - (d or a)) <= 1
                       for nm, a, d in stops):
                    match = stops
                    break
            if not match:
                continue
            inside = [nm in nanao_name2id for nm, _, _ in match]
            blocks = []
            if not inside[0] and any(inside):          # 前段在 IR：金沢 → … → 第一個七尾線站
                k = inside.index(True)
                blocks.append(match[:k + 1])
            if not inside[-1] and any(inside):         # 後段在 IR：最後一個七尾線站 → … → 金沢
                k = len(inside) - 1 - inside[::-1].index(True)
                blocks.append(match[k:])
            added = False
            for b in blocks:
                outside = {nm for nm, _, _ in b if nm not in nanao_name2id}
                op = next((o for o, sts in OPERATORS if outside <= sts), None)
                if not op:
                    continue
                added = True
                v = [0] + [1] * (len(b) - 2) + [3]
                head = b[0][0] in nanao_name2id          # 區塊開頭是七尾線站 → 上行（往金沢）
                edge = b[0] if head else b[-1]
                if op["system_name"] == "IR石川鐵道" and edge[0] != junction                         and edge[0] in jr_km and junction in ir_km:
                    # 不停津幡：IR 區塊改成 金沢…→津幡（通過），七尾線段補上津幡通過點，
                    # 讓組合系統能在 IR 段與七尾線段之間連續畫線
                    ir_st = b[1] if head else b[-2]
                    d1 = abs(ir_km[junction] - ir_km.get(ir_st[0], ir_km[junction]))
                    d2 = abs(jr_km[edge[0]] - jr_km[junction])
                    t0, t1 = (ir_st[2], edge[1]) if not head else (edge[2], ir_st[1])
                    tj = round(t0 + (t1 - t0) * (d1 / (d1 + d2) if not head else d2 / (d1 + d2)), 1)
                    jstop = (junction, tj, tj)
                    b = [jstop] + b[1:] if head else b[:-1] + [jstop]
                    v = [0] + [1] * (len(b) - 2) + [3]
                    v[0 if head else -1] = 2
                    jr_seg = segs[-1] if head else segs[0]
                    jid = nanao_name2id[junction]
                    if jid not in jr_seg["s"]:
                        if head:
                            jr_seg["v"][-1] = 1
                            jr_seg["s"].append(jid); jr_seg["t"] += [tj, tj]; jr_seg["v"].append(2)
                        else:
                            jr_seg["v"][0] = 1
                            jr_seg["s"].insert(0, jid); jr_seg["t"][:0] = [tj, tj]; jr_seg["v"].insert(0, 2)
                t["segments"].append({
                    "id": "other_" + op["system_name"],
                    "s": [nanao_name2id.get(nm, nm) for nm, _, _ in b],
                    "t": [x for _, a, d in b for x in (a, d)],
                    "v": v,
                    "is_other": True, **op})
            n += added
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        print(f"📄 {fn}: 補上他社區間（IR／のと鉄道）{n} 班")
        total += n
    if total == 0:
        print("⚠️ 沒有任何配對，請用 --fetch 重爬")


if __name__ == "__main__":
    main()
