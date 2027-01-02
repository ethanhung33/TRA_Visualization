#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tourist_trains.py — 駅探沒有列出的觀光列車：手工整理的時刻加進成品班表

資料寫在 data/Japan/<系統>/script/tourist_trains.json：
    {"types": {"ろくもん": [深色模式, 淺色模式]},         # 顏色，車種篩選自成「観光列車」一組
     "trains": [{"no", "type", "source"（出處）, "note"（選用）, "dates": ["2027-01-08", …],
                 "runs": [["軽井沢 10:29", "上田 11:24-11:34", "長野 12:37"], …]}]}
- runs：一般只有一段。途中折返的車在折返站切成數段，寫入後是以 coupled_with direct 相接的幾班車。
- "站名 到-發"；前面加 "~" 是推估的通過時刻（有停留時間的是不載客的運轉停車，他社區間也適用）。只寫知道的站，中間的通過站沿拓樸內插。
- "tour_only": true（選用）：整團包下的列車（瑞風、ななつ星、四季島…），只畫在運行圖上，不列入轉乘查詢、等時圈與直達圖。
  多日行程一天一筆，時刻不明的夜間與回送區間直接斷開。
- "cancelled"（選用）：已公布停駛的車 [{"types": [車種], "from", "to", "source"}]，把 from～to（含）從抓來的行駛日拿掉，
  一天都不剩的車整筆移除。拿掉的日期要重轉班表才會回來。
- "redate"（選用）：駅探只列到某一天、行駛日不完整的車 [{"nos": [主鍵], "dates", "source"}]，行駛日整個換成這份。
- 他社區間寫成 {"other": 公司, "path": 系統路徑（沒收錄的公司省略）, "stops": [...]}，兩側的交界站都要寫。

各系統的 convert_timetable.py 最後會呼叫 apply()；只改了手工資料時直接執行：
    py tools/tourist_trains.py [系統…]        # 省略＝全部；可重複執行（先移除舊的再加）
之後照常 build_setting.py → pack_timetable.py。
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from interpolate_passes import PassInterpolator   # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / "data/Japan"
SOURCE = "tourist_trains"
GROUP = "観光列車"


def load(system_dir):
    return json.loads((Path(system_dir) / "script/tourist_trains.json").read_text(encoding="utf-8"))


def minutes(text):
    h, m = text.split(":")
    return int(h) * 60 + int(m)


def parse(stop):
    """"~八代 11:02" → (站名, 到, 發, 是否通過)"""
    name, times = stop.split(" ")
    ts = [minutes(x) for x in times.split("-")]
    return name.lstrip("~"), ts[0], ts[-1], name.startswith("~")


class Builder:
    def __init__(self, topo):
        self.ip = PassInterpolator(topo)
        self.segs, self.ids = {}, {}
        for seg in topo["segments"]:
            for st in seg["stations"]:
                self.ids.setdefault(st["name"], st["id"])
                self.segs.setdefault(st["id"], []).append(seg["id"])

    def own(self, stops):
        """相鄰兩站一段，共用的路段優先；跨路段的由 PassInterpolator 找路並補通過站。"""
        pts = [(self.ids[n], a, d, 2 if p else 1) for n, a, d, p in stops]
        out = []
        for x, y in zip(pts, pts[1:]):
            both = [s for s in self.segs[x[0]] if s in self.segs[y[0]]]
            out.append({"id": (both or self.segs[y[0]])[0], "s": [x[0], y[0]],
                        "t": [x[1], x[2], y[1], y[2]], "v": [x[3], y[3]]})
        return out

    def other(self, part):
        stops = [parse(s) for s in part["stops"]]
        last = len(stops) - 1
        out = {"id": f"other_{part['other']}", "s": [self.ids.get(n, n) for n, *_ in stops],
                "t": [v for _, a, d, _ in stops for v in (a, d)],
                "v": [0 if i == 0 else 3 if i == last else 2 if p else 1 for i, (*_, p) in enumerate(stops)],
                "is_other": True, "system_name": part["other"]}
        if "path" in part:          # 沒收錄的公司不寫
            out["system_path"] = part["path"]
        return out

    def run(self, parts):
        out, buf = [], []
        for p in [*parts, None]:
            if isinstance(p, str):
                buf.append(parse(p))
                continue
            out += self.own(buf)
            buf = []
            if p:
                out.append(self.other(p))
        if any(b < a for seg in out for a, b in zip(seg["t"], seg["t"][1:])):
            raise ValueError(f"時刻倒退：{parts}")
        train = {"segments": out}
        self.ip.process_train(train)
        return train["segments"]

    def build(self, t):
        runs = [self.run(r) for r in t["runs"]]
        nos = [t["no"] if i == 0 else f"{t['no']}|{r[0]['s'][0]}" for i, r in enumerate(runs)]
        out = []
        for i, segments in enumerate(runs):
            item = {"no": nos[i], "type": t["type"], "operation": "irregular", "dates": sorted(t["dates"]),
                    "source": SOURCE, "segments": segments}
            if t.get("tour_only"):
                item["tour_only"] = True
            links = []
            if i:
                links.append({"train_id": nos[i - 1], "station_id": segments[0]["s"][0], "action": "direct"})
            if i + 1 < len(runs):
                links.append({"train_id": nos[i + 1], "station_id": segments[-1]["s"][-1], "action": "direct"})
            if links:
                item["coupled_with"] = links
            out.append(item)
        return out


def cancel(data, rules):
    """拿掉停駛的日期；回傳（剩下的車, 拿掉幾個日期, 整筆移除的主鍵）。"""
    out, days, gone = [], 0, set()
    for t in data:
        for r in rules:
            if t["type"] not in r["types"]:
                continue
            if "dates" not in t:
                raise ValueError(f"{t['no']} 沒有行駛日清單，無法只停駛幾天")
            keep = [d for d in t["dates"] if not r["from"] <= d <= r["to"]]
            days += len(t["dates"]) - len(keep)
            t["dates"] = keep
        if t.get("dates") == []:
            gone.add(t["no"])
        else:
            out.append(t)
    if any(c["train_id"] in gone for t in out for c in t.get("coupled_with", [])):
        raise ValueError(f"停駛的車還有別的車與它相接：{gone}")
    return out, days, gone


def redate(data, rules):
    """行駛日換成官方公布的完整清單；平日、假日兩檔都要有這班車。"""
    by_no = {t["no"]: t for t in data}
    for r in rules:
        for no in r["nos"]:
            if no not in by_no:
                raise ValueError(f"要改行駛日的車不存在：{no}")
            by_no[no].pop("exclude_dates", None)
            by_no[no].update(operation="irregular", dates=sorted(r["dates"]))


def apply(system_dir):
    """平日、假日兩檔都放，由 dates 決定哪天顯示。"""
    system_dir = Path(system_dir)
    topo = json.loads((system_dir / "json/topology.json").read_text(encoding="utf-8"))
    builder, hand = Builder(topo), load(system_dir)
    add = [item for t in hand["trains"] for item in builder.build(t)]
    if builder.ip.unreachable or builder.ip.implausible:
        raise ValueError(f"找不到路：{dict(builder.ip.unreachable)} {dict(builder.ip.implausible)}")
    for day in ("weekday", "holiday"):
        path = system_dir / f"json/timetable/timetable_{day}.json"
        data = [x for x in json.loads(path.read_text(encoding="utf-8")) if x.get("source") != SOURCE]
        redate(data, hand.get("redate", []))
        data, days, gone = cancel(data, hand.get("cancelled", []))
        if days:
            print(f"   {path.name}: 停駛拿掉 {days} 個行駛日，整筆移除 {sorted(gone)}")
        clash = {x["no"] for x in data} & {x["no"] for x in add}
        if clash:
            raise ValueError(f"{path.name} 已有同號的車：{clash}")
        path.write_text(json.dumps(data + add, ensure_ascii=False), encoding="utf-8")
    print(f"🚃 {system_dir.name}: 觀光列車 {len(add)} 筆 {sorted({x['type'] for x in add})}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    names = sys.argv[1:] or sorted(p.parents[1].name for p in ROOT.glob("*/script/tourist_trains.json"))
    for name in names:
        apply(ROOT / name)
