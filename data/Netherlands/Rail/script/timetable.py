"""下載荷蘭全國 GTFS（gtfs.ovapi.nl），只抽出鐵路的部分到 raw/。

    py data/Netherlands/Rail/script/timetable.py            # 有新版才下載
    py data/Netherlands/Rail/script/timetable.py --local X.zip   # 用已下載的檔案

對方的使用規範：User-Agent 要說明用途、用 If-Modified-Since、不要頻繁抓（班表一天最多更新一次）。
"""
import argparse
import csv
import email.utils
import io
import os
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
URL = "https://gtfs.ovapi.nl/nl/gtfs-nl.zip"
UA = "train-diagram-viewer/1.0 (non-commercial timetable visualisation)"
RAW = Path(__file__).resolve().parent.parent / "raw"
RAIL = "2"      # GTFS route_type


def download(dest):
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    if dest.exists():
        req.add_header("If-Modified-Since", email.utils.formatdate(dest.stat().st_mtime, usegmt=True))
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            tmp = dest.with_suffix(".part")
            with open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            os.replace(tmp, dest)
            stamp = email.utils.parsedate_to_datetime(r.headers["Last-Modified"]).timestamp()
            os.utime(dest, (stamp, stamp))
            print(f"⬇️  已下載 {dest.stat().st_size / 1e6:.0f} MB")
    except urllib.error.HTTPError as e:
        if e.code != 304:
            raise
        print("✅ 已是最新版")


def extract(zip_path):
    z = zipfile.ZipFile(zip_path)

    def lines(name):
        return io.TextIOWrapper(z.open(name), "utf-8-sig", newline="")

    def save(name, rows):
        with open(RAW / name, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, rows[0].keys())
            w.writeheader()
            w.writerows(rows)
        print(f"   {name}: {len(rows)}")

    save("agency.txt", list(csv.DictReader(lines("agency.txt"))))
    routes = [r for r in csv.DictReader(lines("routes.txt")) if r["route_type"] == RAIL]
    save("routes.txt", routes)
    route_ids = {r["route_id"] for r in routes}
    trips = [t for t in csv.DictReader(lines("trips.txt")) if t["route_id"] in route_ids]
    save("trips.txt", trips)
    services = {t["service_id"] for t in trips}
    save("calendar_dates.txt", [c for c in csv.DictReader(lines("calendar_dates.txt")) if c["service_id"] in services])

    # stop_times 有 1 GB：trip_id 在第一欄、stop_id 在第三欄，先用字串篩，不必每列都解析
    trip_ids, used, n = {t["trip_id"] for t in trips}, set(), 0
    with lines("stop_times.txt") as f, open(RAW / "stop_times.txt", "w", encoding="utf-8", newline="") as o:
        head = f.readline()
        if not head.startswith("trip_id,stop_sequence,stop_id,"):
            sys.exit(f"❌ stop_times.txt 的欄位順序變了：{head}")
        o.write(head)
        for line in f:
            if line[:line.index(",")] in trip_ids:
                o.write(line)
                used.add(line.split(",", 3)[2])
                n += 1
    print(f"   stop_times.txt: {n}")
    stops = list(csv.DictReader(lines("stops.txt")))
    keep = used | {s["parent_station"] for s in stops if s["stop_id"] in used}
    save("stops.txt", [s for s in stops if s["stop_id"] in keep])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", type=Path)
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)
    path = args.local or RAW / "gtfs-nl.zip"
    if not args.local:
        download(path)
    extract(path)
