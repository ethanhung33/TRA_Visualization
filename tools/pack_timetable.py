"""把時刻表 JSON 壓成前端讀的二進位檔（timetable_xxx.json → 同目錄的 timetable_xxx.bin）。

用法：
    py tools/pack_timetable.py                     # 全部系統，只重做 JSON 比 .bin 新的
    py tools/pack_timetable.py Japan/JR_East ...   # 只做指定系統
    py tools/pack_timetable.py --force             # 全部重做
    py tools/pack_timetable.py --unpack            # 反過來：從 .bin 還原本機缺少的 JSON（已有的不會覆寫）

各系統的轉換腳本與工具仍然讀寫 JSON，但 JSON 只留在本機（.gitignore 排除），提交與上線的是 .bin。
剛 clone 下來，或切到還有提交 JSON 的舊分支再切回來（git 會把 JSON 刪掉）時，用 --unpack 還原。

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
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "data"
MAGIC = b"TTB1"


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


def unpack(data):
    """pack() 的反向，與 core.js 的 unpackTimetable() 相同"""
    raw = gzip.decompress(data)
    if raw[:4] != MAGIC:
        raise ValueError("不是班表檔")

    def reader(pos):
        while True:
            n = shift = 0
            while True:
                b = raw[pos]
                pos += 1
                n |= (b & 127) << shift
                shift += 7
                if b < 128:
                    break
            yield n, pos

    def size(pos):
        return next(reader(pos))

    length, pos = size(4)
    table = json.loads(raw[pos:pos + length])
    count, pos = size(pos + length)
    streams = []
    for _ in range(5):
        length, pos = size(pos)
        streams.append(pos)
        pos += length
    if pos != len(raw):
        raise ValueError("班表檔不完整")
    head, s, run, dwell = (reader(start) for start in streams[:4])
    v = streams[4]

    def signed(n):
        return n >> 1 if n % 2 == 0 else -(n + 1 >> 1)

    def ticks(n):
        return signed(n >> 1) * (1 if n & 1 else 100)

    def fields():
        return {key: table["values"][next(head)[0]] for key in table["shapes"][next(head)[0]]}

    trains = []
    for _ in range(count):
        train = fields()
        train["segments"] = []
        clock = 0
        for _ in range(next(head)[0]):
            seg = fields()
            n, sid = next(head)[0], 0
            seg.update(s=[], t=[], v=list(raw[v:v + n]))
            v += n
            for _ in range(n):
                sid += signed(next(s)[0])
                seg["s"].append(table["stations"][sid])
                for stream in (run, dwell):
                    clock += ticks(next(stream)[0])
                    seg["t"].append(clock // 100 if clock % 100 == 0 else clock / 100)
            train["segments"].append(seg)
        trains.append(train)
    return trains


def convert(job):
    """(來源, 目的) → 兩邊的位元組數"""
    src, dst = job
    raw = src.read_bytes()
    if dst.suffix == ".bin":
        data = pack(json.loads(raw))
    else:
        data = ("[\n" + ",\n".join(dumps(train) for train in unpack(raw)) + "\n]\n").encode()
    dst.write_bytes(data)
    if dst.suffix == ".json":       # 時間設成與 .bin 相同，才不會被當成較新的 JSON
        os.utime(dst, (src.stat().st_atime, src.stat().st_mtime))
    return len(raw), len(data)


def main():
    parser = argparse.ArgumentParser(description="時刻表 JSON ⇄ 前端讀的 .bin")
    parser.add_argument("systems", nargs="*", help="系統目錄，如 Japan/JR_East；省略＝全部")
    parser.add_argument("--force", action="store_true", help="不管新舊全部重壓")
    parser.add_argument("--unpack", action="store_true", help="從 .bin 還原缺少的 JSON")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    folders = [ROOT / name / "json/timetable" for name in args.systems] or sorted(ROOT.glob("*/*/json/timetable"))
    jobs = {}
    for folder in folders:
        if not folder.is_dir():
            sys.exit(f"找不到 {folder}")
        for src in sorted(folder.glob("timetable_*.bin" if args.unpack else "timetable_*.json")):
            dst = src.with_suffix(".json" if args.unpack else ".bin")
            if not dst.exists() or not args.unpack and (args.force or dst.stat().st_mtime < src.stat().st_mtime):
                jobs.setdefault(folder, []).append((src, dst))
    if not jobs:
        print("沒有缺少的 JSON" if args.unpack else "都是最新的，不必重做")
        return
    total = [0, 0]
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        results = pool.map(convert, [job for group in jobs.values() for job in group], chunksize=4)
        for folder, group in jobs.items():
            sizes = [next(results) for _ in group]
            before, after = (sum(column) for column in zip(*sizes))
            total = [total[0] + before, total[1] + after]
            print(f"{folder.parent.parent.relative_to(ROOT).as_posix()}：{len(group)} 檔，{before / 1000:,.0f} KB → {after / 1000:,.0f} KB")
    print(f"合計 {total[0] / 1e6:.2f} MB → {total[1] / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
