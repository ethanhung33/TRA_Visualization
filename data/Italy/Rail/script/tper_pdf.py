"""Trenitalia Tper 的時刻表 PDF（raw/Regionale_Emilia_*.pdf）→ raw/tper_columns.json：每一欄（車次）一筆。

    py -m pip install pymupdf
    py data/Italy/Rail/script/tper_pdf.py

表格是一班車一欄，儲存格都有框線，照座標讀就好；行駛日要看欄內的符號與頁邊的註腳（由 tper.py 解讀）。
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pymupdf

sys.stdout.reconfigure(encoding="utf-8")
RAW = Path(__file__).resolve().parent.parent / "raw"

# infotra1 字型的車種圖示
KIND = {"L": "R", "o": "RV", "0": "BUS", "¥": "FR", "C": "IC", "M": "S", "A": "ICN"}
# LogoFS 字型：時刻左邊的行駛日符號
DAYS = {"\x1a": "~", ":": "feriali", ";": "festivi", "7": "A", "8": "B", "9": "C"}


def spans(page):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            for s in line["spans"]:
                if s["text"].strip():
                    x0, y0, x1, y1 = s["bbox"]
                    yield {"x0": x0, "x1": x1, "y": (y0 + y1) / 2, "x": (x0 + x1) / 2, "size": s["size"],
                           "font": s["font"].split("+")[-1], "text": s["text"]}


def legend(items):
    """頁邊的說明：註腳圖示（數字或字母）開頭，後面跟著文字，會換行、斷字；放不下時接到表格下方的另一欄。"""
    notes, key = {}, None
    edges = []                                      # 各欄的左緣＝註腳圖示的位置；頁邊那一欄排最前面
    for x in sorted(s["x0"] for s in items if s["font"] in ("Infotra2", "FontTimeNotes") and s["size"] < 7):
        if not edges or x - edges[-1] > 60:
            edges.append(x)
    top = {x: min(s["y"] for s in items if s["x0"] >= x - 2 and (x == edges[-1] or s["x0"] < edges[edges.index(x) + 1] - 2))
           for x in edges}
    order = sorted(edges, key=lambda x: (top[x] > 150, x))
    column = lambda s: order.index(max([x for x in edges if x <= s["x0"] + 2], default=edges[0])) if edges else 0
    for s in sorted(items, key=lambda s: (column(s), round(s["y"]), s["x0"])):
        if s["font"] in ("Infotra2", "FontTimeNotes") and s["size"] < 7:
            key = s["font"][0] + s["text"].strip()
            notes.setdefault(key, "")
        elif key and s["font"].startswith("Arial") and s["size"] < 7:
            old = notes[key]
            text = s["text"].strip()
            notes[key] = old[:-1] + text if re.search(r"[a-zà-ù]-$", old) else f"{old} {text}".strip()
    return notes


def tables(page):
    """框線 → [(表格左右, 每欄的 x 範圍, 標題列 y, 內文 y)]"""
    rects = {tuple(round(v, 1) for v in it[1]) for g in page.get_drawings() if g["type"] == "s"
             for it in g["items"] if it[0] == "re"}
    bands = defaultdict(set)
    for x0, y0, x1, y1 in rects:
        bands[y0, y1].add((x0, x1))
    heads = sorted((y, sorted(xs)) for y, xs in bands.items() if len(xs) > 1)
    out = []
    for (y0, y1), xs in heads:
        if not out or xs != out[-1][0] or y0 > out[-1][1][-1][1] + 2:
            out.append((xs, []))
        out[-1][1].append((y0, y1))
    return out


def read(page, number):
    items = list(spans(page))
    found = tables(page)
    if not found:
        return []
    inside = lambda s: any(xs[0][0] <= s["x"] <= xs[-1][1] and ys[0][0] <= s["y"] <= ys[-1][1] for xs, ys in found)
    outside = [s for s in items if not inside(s) and s["y"] < page.rect.height - 25]        # 最下面是頁碼
    # 一頁可能有兩個時刻表，各有自己的標題與註腳編號 → 依標題的高度分開
    big = sorted((s for s in outside if s["font"].startswith("Arial") and s["size"] > 8), key=lambda s: (round(s["y"]), s["x0"]))
    starts = [s["y"] for s in big if s["size"] > 11]
    part = lambda y: max([k for k, top in enumerate(starts) if top <= y + 12], default=0)
    notes = [legend([s for s in outside if part(s["y"]) == k]) for k in range(max(1, len(starts)))]
    titles = [" ".join(s["text"].strip() for s in big if part(s["y"]) == k) for k in range(max(1, len(starts)))]
    columns = []
    for xs, ys in found:
        head, tail = ys[0], ys[-1][1]
        here_notes, title = notes[part(head[0])], titles[part(head[0])]
        here = [s for s in items if head[0] <= s["y"] <= tail and xs[0][0] <= s["x"] <= xs[-1][1]]
        left = [s for s in here if s["x"] < xs[0][1]]
        rows = []                                   # [y, 站名, 是否到站列, 里程]
        for s in sorted((s for s in left if s["font"].startswith("Arial") and s["size"] < 7), key=lambda s: (s["y"], s["x0"])):
            if not rows or s["y"] - rows[-1][0] > 2.5:
                rows.append([s["y"], "", False, None])
            row, text = rows[-1], s["text"].strip()
            if "BoldItalic" in s["font"]:           # 斜體的站名：接續的別班車，不是這班車的時刻
                row[1] = None
            if row[1] is None:
                continue
            if s["font"] == "Arial-ItalicMT" and text in ("a", "d", "p"):
                row[2] = text
            elif re.fullmatch(r"\d+|-", text) and s["x1"] < xs[0][0] + 10:
                row[3] = None if text == "-" else int(text)
            else:
                row[1] = f"{row[1]} {text}".strip()
        for x0, x1 in xs[1:]:
            col = [s for s in here if x0 < s["x"] < x1]
            top = [s for s in col if s["y"] < head[1]]
            no = [s["text"].strip() for s in top if s["font"].startswith("Arial")]
            if not no:
                continue
            rec = {"page": number, "title": title, "no": " ".join(no), "kind": [], "notes": [], "from": "", "to": "", "calls": []}
            for s in sorted(top, key=lambda s: (s["y"], s["x0"])):
                if s["font"] == "infotra1":
                    rec["kind"].append(s["text"].strip())
                elif s["font"] == "Infotra2":
                    rec["notes"] += [here_notes.get("I" + n, f"?{n}") for n in s["text"].split()]
            for y, station, mark, km in rows:
                cell = sorted((s for s in col if abs(s["y"] - y) < 2.5 and s["y"] > head[1]), key=lambda s: s["x0"])
                text = " ".join(s["text"].strip() for s in cell if s["font"].startswith("Arial"))
                if station is None:
                    continue
                if station in ("Provenienza", "Destinazione"):
                    rec["from" if station == "Provenienza" else "to"] = text
                    continue
                if not (m := re.search(r"\b(\d\d)\.(\d\d)\b", text)):
                    if "|" in text:
                        rec["calls"].append([station, mark, km, None, "", ""])
                    continue
                day = "".join(DAYS.get(s["text"].strip(), "?" + s["text"]) for s in cell if s["font"] == "LogoFS")
                note = " / ".join(here_notes.get("F" + s["text"].strip(), "?" + s["text"]) for s in cell if s["font"] == "FontTimeNotes")
                rec["calls"].append([station, mark, km, int(m[1]) * 60 + int(m[2]), day, note])
            columns.append(rec)
    return columns


def main():
    pdf = pymupdf.open(sorted(RAW.glob("Regionale_Emilia_*.pdf"))[-1])
    columns = [c for i in range(len(pdf)) for c in read(pdf[i], i + 1)]
    out = RAW / "tper_columns.json"
    out.write_text(json.dumps(columns, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"✅ {out.name}：{len(columns)} 欄")


if __name__ == "__main__":
    main()
