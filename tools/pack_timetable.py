"""把時刻表 JSON 壓成前端直接讀的二進位檔（timetable_xxx.json → 同目錄的 timetable_xxx.bin）。

用法：
    py tools/pack_timetable.py                     # 全部系統，只重做 JSON 比 .bin 新的
    py tools/pack_timetable.py Japan/JR_East ...   # 只做指定系統
    py tools/pack_timetable.py --force             # 全部重做

只處理整季／全年共用一份的班表（WEEKEND_FILE、SINGLE_FILE）；台鐵、高鐵每天一檔，單檔本來就小，照舊讀 JSON。
JSON 仍是唯一的原始資料：其他工具都讀 JSON，.bin 隨時可以刪掉重做，沒有 .bin 時前端會改讀 JSON。

格式（整份再 gzip；數字一律是 varint，有正負的先做 zigzag）：
    "TTB1"
    字典長度、字典（JSON：{"shapes": [欄位名稱清單…], "values": [出現過的欄位值…], "stations": [站 id…]}）
    車次數
    六條資料流，各為「位元組數＋內容」：
        head   每車次：shape、各欄位的值編號、區間數；接著每區間：shape、各欄位的值編號、站數
        s      站 id 編號，與同區間前一站的差
        run    到站時刻 − 前一個時刻（每車次從 0 起算）
        dwell  發車時刻 − 到站時刻
        v      停靠類型，每站 1 byte
    時刻差：整數分鐘存成 差×2，其餘存成 (差×100)×2＋1
時刻存到 0.01 分。推算出來的通過時刻（v=2）可能有更多位小數，會四捨五入（最多差 0.3 秒）；停靠時刻超過兩位則報錯。
解碼在 core.js 的 unpackTimetable()，改格式時兩邊要一起改，並換掉開頭的 "TTB1"。
"""
import argparse
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"
MAGIC = b"TTB1"
STRATEGIES = ("WEEKEND_FILE", "SINGLE_FILE")


def dumps(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def put(buf, n):
    while n > 127:
        buf.append(n & 127 | 128)
        n >>= 7
    buf.append(n)


def zigzag(n):
    return n * 2 if n >= 0 else -n * 2 - 1


class Table:
    """值 → 編號；以 JSON 文字比對，1 與 "1"、1 與 true 才不會混在一起。"""

    def __init__(self):
        self.index, self.items = {}, []

    def __call__(self, item):
        key = dumps(item)
        if key not in self.index:
            self.index[key] = len(self.items)
            self.items.append(item)
        return self.index[key]


def pack(trains):
    shapes, values, stations = Table(), Table(), Table()
    head, s, run, dwell, v = (bytearray() for _ in range(5))

    def put_fields(obj, skip):
        keys = [k for k in obj if k not in skip]
        put(head, shapes(keys))
        for k in keys:
            put(head, values(obj[k]))

    def put_time(buf, diff):    # diff 的單位是 0.01 分
        if diff % 100 == 0:
            put(buf, zigzag(diff // 100) * 2)
        else:
            put(buf, zigzag(diff) * 2 + 1)

    for train in trains:
        put_fields(train, ("segments",))
        put(head, len(train["segments"]))
        clock = 0
        for seg in train["segments"]:
            n = len(seg["s"])
            if len(seg["t"]) != n * 2 or len(seg["v"]) != n:
                raise ValueError(f"車次 {train.get('no')} 的 {seg.get('id')}：s、t、v 長度不合")
            put_fields(seg, ("s", "t", "v"))
            put(head, n)
            prev = 0
            for sid in seg["s"]:
                i = stations(sid)
                put(s, zigzag(i - prev))
                prev = i
            for i, minute in enumerate(seg["t"]):
                tick = round(minute * 100)
                if abs(tick / 100 - minute) > 1e-6 and seg["v"][i // 2] != 2:
                    raise ValueError(f"車次 {train.get('no')} 的時刻 {minute} 超過小數兩位")
                put_time(dwell if i & 1 else run, tick - clock)
                clock = tick
            v += bytes(seg["v"])

    out = bytearray(MAGIC)
    table = dumps({"shapes": shapes.items, "values": values.items, "stations": stations.items}).encode()
    put(out, len(table))
    out += table
    put(out, len(trains))
    for stream in (head, s, run, dwell, v):
        put(out, len(stream))
        out += stream
    return gzip.compress(bytes(out), 9, mtime=0)    # mtime=0：內容沒變時輸出也完全相同


def main():
    parser = argparse.ArgumentParser(description="把時刻表 JSON 壓成前端讀的 .bin")
    parser.add_argument("systems", nargs="*", help="系統目錄，如 Japan/JR_East；省略＝全部")
    parser.add_argument("--force", action="store_true", help="不管新舊全部重做")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    dirs = [ROOT / name for name in args.systems] or sorted(p.parent.parent for p in ROOT.glob("*/*/json/setting.json"))
    before = after = 0
    for folder in dirs:
        setting = json.loads((folder / "json/setting.json").read_text(encoding="utf-8"))
        if setting.get("data_fetch_strategy") not in STRATEGIES:
            continue
        for src in sorted((folder / "json/timetable").glob("timetable_*.json")):
            dst = src.with_suffix(".bin")
            if not args.force and dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime:
                continue
            raw = src.read_bytes()
            data = pack(json.loads(raw))
            dst.write_bytes(data)
            before += len(raw)
            after += len(data)
            print(f"{src.relative_to(ROOT).as_posix()}：{len(raw) / 1000:,.0f} KB → {len(data) / 1000:,.0f} KB")
    print(f"合計 {before / 1e6:.1f} MB → {after / 1e6:.2f} MB" if after else "都是最新的，不必重做")


if __name__ == "__main__":
    main()
