#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 下載名鐵官方「路線別時刻表」PDF 並解析 → raw/raw_timetable.json

資料源：https://www.meitetsu.co.jp/train/timetable/index.html（約 60 個 PDF，每線 × 平日/土休 × 上下行）
檔名 `YYYYMMDD_<線>_<W|H><1|2>.pdf`：W=平日、H=土・休日；1=下り、2=上り。

需要 poppler 的 pdftotext（`winget install oschwartz10612.Poppler`）。注意 Git for Windows 內附的
xpdf 版 pdftotext 沒有 -bbox 而且抽不出日文，不能用；可用環境變數 PDFTOTEXT 指定執行檔。

用法：
    py data/Japan/Meitetsu/script/timetable.py                     # PDF 放系統暫存目錄
    py data/Japan/Meitetsu/script/timetable.py --pdf-dir <目錄>     # 已有的檔不重抓
"""
import os
import re
import sys
import glob
import json
import time
import shutil
import argparse
import tempfile
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import requests

sys.path.insert(0, str(Path(__file__).parent))
from parse_pdf import parse_bbox   # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = "https://www.meitetsu.co.jp"
INDEX = BASE + "/train/timetable/index.html"
HEADERS = {"User-Agent": "Mozilla/5.0"}
OUT = Path(__file__).parent.parent / "raw" / "raw_timetable.json"
OUT.parent.mkdir(exist_ok=True)
NAME = re.compile(r"(\d{8})_([A-Z]{2})_([WH])([12])(?:_\d+)?\.pdf$")


def find_pdftotext():
    cands = [os.environ.get("PDFTOTEXT"), shutil.which("pdftotext")]
    cands += glob.glob(os.path.expandvars(
        r"%LOCALAPPDATA%\Microsoft\WinGet\Packages\oschwartz10612.Poppler*\poppler*\Library\bin\pdftotext.exe"))
    for c in filter(None, cands):
        h = subprocess.run([c, "-h"], capture_output=True, text=True, errors="replace")
        if "-bbox" in h.stdout + h.stderr:
            return c
    sys.exit("❌ 找不到 poppler 的 pdftotext（需支援 -bbox）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", default=os.path.join(tempfile.gettempdir(), "meitetsu_pdf"))
    args = ap.parse_args()
    pdf_dir = Path(args.pdf_dir)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    exe = find_pdftotext()

    r = requests.get(INDEX, headers=HEADERS, timeout=30)
    r.raise_for_status()
    links = sorted(set(re.findall(r'href="([^"]+\.pdf)"', r.text)))
    jobs = [(u, NAME.search(u)) for u in links]
    jobs = [(u, m) for u, m in jobs if m]
    keys = [m.group(2, 3, 4) for _, m in jobs]
    if len(keys) != len(set(keys)) or len(keys) < 60:
        sys.exit(f"❌ PDF 清單異常：{len(keys)} 個（重複或缺漏），網站可能改版")
    for u, _ in jobs:
        f = pdf_dir / u.rsplit("/", 1)[1]
        if not f.exists():
            d = requests.get(BASE + u, headers=HEADERS, timeout=60)
            d.raise_for_status()
            f.write_bytes(d.content)
            time.sleep(1)

    def extract(u):
        f = pdf_dir / u.rsplit("/", 1)[1]
        return subprocess.run([exe, "-enc", "UTF-8", "-bbox", str(f), "-"],
                              capture_output=True, check=True).stdout.decode("utf-8")
    with ThreadPoolExecutor(max_workers=4) as ex:
        texts = list(ex.map(extract, [u for u, _ in jobs]))

    raw, problems = {"weekday": [], "holiday": []}, []
    for (u, m), text in zip(jobs, texts):
        trains, probs = parse_bbox(text, "_".join(m.group(2, 3, 4)))
        raw["weekday" if m.group(3) == "W" else "holiday"] += trains
        problems += probs
    print("⚠️  版面問題：" if problems else "✅ 版面解析無異常", len(problems))
    for p in problems[:30]:
        print("   ", p)
    if not raw["weekday"] or not raw["holiday"]:
        sys.exit("❌ 解析到 0 班，不寫檔")
    raw["revision"] = max(m.group(1) for _, m in jobs)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write('{"revision":"%s",\n' % raw["revision"])
        for i, day in enumerate(("weekday", "holiday")):
            rows = ",\n".join(json.dumps(t, ensure_ascii=False, separators=(",", ":")) for t in raw[day])
            f.write(f'"{day}":[\n{rows}\n]' + (",\n" if i == 0 else "}\n"))
    print(f"💾 {OUT}：平日 {len(raw['weekday'])} 欄、土休 {len(raw['holiday'])} 欄（改正日 {raw['revision']}）")


if __name__ == "__main__":
    main()
