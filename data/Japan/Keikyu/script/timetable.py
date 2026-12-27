#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
timetable.py — 京急「全線時刻表」PDF → raw/raw_timetable.json（每一欄一筆）

需要 PyMuPDF 與 fonttools（py -m pip install pymupdf fonttools）。
PDF 是文字格式：時刻是真正的數字；レ（通過）、‖（不經過）、車種標籤是自訂字型，而且每頁編碼不同，
所以用字形輪廓的雜湊辨認（GLYPHS）。出現沒看過的字形會中止，表示 PDF 換了字型，要重新對照。
每列以「着／発／〃」定位，整頁的列必須與 DOWN／UP 樣板完全一致，否則中止。

用法：timetable.py [已下載的 PDF 路徑]
"""
import hashlib
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf
from fontTools.cffLib import CFFFontSet
from fontTools.pens.recordingPen import RecordingPen

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
RAW_DIR.mkdir(exist_ok=True)
URL = "https://www.keikyu.co.jp/ride/kakueki/pdf/schedule_all.pdf"

GLYPHS = {
    "3bce81": "レ", "680e9d": "レ", "5d026e": "‖", "dea7aa": "―", "72dda9": "―",
    "e39f77": "急行", "a357c1": "特急", "34d0c4": "快特", "72753b": "アクセス特急", "0de9aa": "エアポート快特",
    "93942c": "快速", "3c83c3": "通勤特急", "62ed47": "ウィング",
    "0ac913": "①", "c78f6c": "②", "05ba7e": "③", "4e0219": "④", "6e128e": "⑤", "f3886d": "⑥",
    "6301d0": "から", "6f75ab": "以下", "9264a5": "直通",
    "38bc03": "下り", "c9cdcf": "上り", "68520a": "一部指定席", "b3068e": "全車指定席",
    # 括號、圓點等排版符號
    "921e6c": "", "743eda": "", "b9df85": "", "fa7f82": "", "bd6d64": "", "e39e62": "", "a5d544": "",
    "6a41d0": "", "d78aed": "",
}
TYPES = {"急行", "特急", "快特", "アクセス特急", "エアポート快特", "快速", "通勤特急", "ウィング"}

# 站名後的 2 ＝ 着、発各一列；ROW 名稱 → (站, "a" 着 / "d" 発 / "" 単獨)
_DOWN = """泉岳寺発 品川2 北品川 新馬場 青物横丁 鮫洲2 立会川 大森海岸 平和島2 大森町 梅屋敷 京急蒲田着
京急蒲田発 糀谷 大鳥居 穴守稲荷 天空橋 羽田空港第３ターミナル着 羽田空港第１・第２ターミナル
雑色発 六郷土手 京急川崎2 八丁畷 鶴見市場 京急鶴見 花月総持寺 生麦2 京急新子安 子安 神奈川新町2 京急東神奈川 神奈川
横浜2 戸部 日ノ出町 黄金町 南太田2 井土ヶ谷 弘明寺 上大岡2 屛風浦 杉田 京急富岡 能見台 金沢文庫2 金沢八景2
六浦 神武寺 逗子・葉山着 追浜発 京急田浦 安針塚 逸見2 汐入 横須賀中央 県立大学 堀ノ内2 京急大津 馬堀海岸 浦賀着
新大津発 北久里浜 京急久里浜2 ＹＲＰ野比 京急長沢 津久井浜 三浦海岸 三崎口着"""
_UP = """三崎口発 三浦海岸 津久井浜 京急長沢 ＹＲＰ野比 京急久里浜2 北久里浜 新大津 浦賀発 馬堀海岸 京急大津 堀ノ内2
県立大学 横須賀中央 汐入 逸見2 安針塚 京急田浦 追浜 逗子・葉山発 神武寺 六浦 金沢八景2 金沢文庫2 能見台 京急富岡2 杉田
屛風浦 上大岡2 弘明寺 井土ヶ谷 南太田2 黄金町 日ノ出町 戸部 横浜2 神奈川 京急東神奈川 神奈川新町2 子安 京急新子安 生麦
花月総持寺 京急鶴見2 鶴見市場 八丁畷 京急川崎2 六郷土手 雑色 羽田空港第１・第２ターミナル発 羽田空港第３ターミナル
天空橋 穴守稲荷 大鳥居 糀谷 京急蒲田着 京急蒲田発 梅屋敷 大森町 平和島2 大森海岸 立会川 鮫洲2 青物横丁 新馬場
北品川 品川2 泉岳寺着"""
_DAISHI = "京急川崎発 港町 鈴木町 川崎大師 東門前 大師橋 小島新田着"
_DAISHI_UP = "小島新田発 大師橋 東門前 川崎大師 鈴木町 港町 京急川崎着"


def template(text):
    """→ [(站名, 着/発/〃)]"""
    out = []
    for w in text.split():
        if w[-1] == "2":
            out += [(w[:-1], "着"), (w[:-1], "発")]
        elif w[-1] in "着発":
            out.append((w[:-1], w[-1]))
        else:
            out.append((w, "〃"))
    return out


class Pdf:
    def __init__(self, data):
        self.doc = pymupdf.open(stream=data, filetype="pdf")
        self.tables, self.unknown = {}, Counter()

    def glyph_table(self, xref):
        """自訂字型的字碼 → 字形名稱（以輪廓辨認）"""
        if xref not in self.tables:
            cff = CFFFontSet()
            cff.decompile(io.BytesIO(self.doc.extract_font(xref)[3]), None)
            chars, table = cff[cff.fontNames[0]].CharStrings, {}
            enc = re.search(r"/Encoding (\d+) 0 R", self.doc.xref_object(xref)).group(1)
            code = 0
            for tok in re.findall(r"/\w+|\d+", self.doc.xref_object(int(enc)).split("/Differences")[1]):
                if tok[0] != "/":
                    code = int(tok)
                    continue
                if tok[1:] in chars:
                    pen = RecordingPen()
                    chars[tok[1:]].draw(pen)
                    table[code] = hashlib.md5(repr(pen.value).encode()).hexdigest()[:6]
                code += 1
            self.tables[xref] = table
        return self.tables[xref]

    def chars(self, page):
        """→ [(x 中心, 基線 y, 字, 字型, 字級, 是否直排)]"""
        fonts = {f[3].split("+")[-1]: f[0] for f in page.get_fonts()}
        out = []
        for block in page.get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    table = None
                    if "EdiF" in span["font"]:
                        table = self.glyph_table(next(x for n, x in fonts.items() if n.endswith(span["font"].split("+")[-1])))
                    for c in span["chars"]:
                        ch = c["c"]
                        if table is not None:
                            h = table.get(ord(ch), "?")
                            if h not in GLYPHS:
                                self.unknown[h] += 1
                            ch = GLYPHS.get(h, "")
                        if ch.strip():
                            x0, _, x1, _ = c["bbox"]
                            out.append(((x0 + x1) / 2, c["origin"][1], ch, span["font"].split("+")[-1], span["size"],
                                        abs(line["dir"][1]) > 0.5))
        return out


def find_rows(chars, tmpl, left, pn, y_min=0):
    """列標籤的 着／発／〃 → [(y, 站, 記號)]，必須與樣板一致"""
    marks = [c for c in chars if c[0] < left and c[2] in "着発〃" and c[1] > y_min]
    xs = Counter(round(c[0]) for c in marks)
    x = max(xs, key=lambda v: xs[v] + xs[v - 1] + xs[v + 1])
    marks = sorted({(round(c[1], 1), c[2]) for c in marks if abs(c[0] - x) < 4})
    pattern = "".join(m for _, m in marks)
    want = "".join(m for _, m in tmpl)
    at = pattern.find(want)
    if at < 0 or pattern.find(want, at + 1) >= 0 and len(want) > 20:
        raise SystemExit(f"第 {pn} 頁的列與樣板不符：\n{pattern}\n{want}")
    rows = [(y, st, m) for (y, _), (st, m) in zip(marks[at:], tmpl)]
    # 站名核對：標籤區同一高度（着発成對時在兩列中間）要出現該站的第一與最後一個字
    for y, st, _ in rows:
        near = "".join(c[2] for c in chars if c[0] < left and abs(c[1] - y) < 5.5)
        last = "" if st.startswith("羽田") else st[-1]       # 土休日第 93 頁把「第１・第２」印成「第１・第３」
        if st[0] not in near or last not in near:
            raise SystemExit(f"第 {pn} 頁 y={y} 應為 {st}，標籤是 {near}")
    return rows, marks[:at], marks[at + len(tmpl):]


def find_columns(chars, left, y0, y1):
    cells = sorted(c[0] for c in chars if c[0] > left and y0 - 3 < c[1] < y1 + 3 and c[2] in ("…", "レ", "‖"))
    groups = []
    for x in cells:
        if groups and x - groups[-1][-1] < 3:
            groups[-1].append(x)
        else:
            groups.append([x])
    return [sum(g) / len(g) for g in groups if len(g) > 2]


def nearest(values, v, tol):
    i = min(range(len(values)), key=lambda k: abs(values[k] - v))
    return i if abs(values[i] - v) <= tol else None


def cell_grid(chars, cols, ys, tol):
    """→ {(欄, 列): 內容}；只取橫排的時刻與記號"""
    grid = defaultdict(list)
    for x, y, ch, font, size, vertical in chars:
        if vertical or not (font.startswith("Zikoku") or ch in ("レ", "‖", "―", "…")):
            continue
        r = nearest(ys, y, 3.2)
        c = nearest(cols, x, tol)
        if r is not None and c is not None:
            grid[c, r].append((x, ch))
    out = {}
    for k, v in grid.items():
        text = "".join(ch for _, ch in sorted(v))
        out[k] = "レ" if "レ" in text else text        # ウィング号的編號（數字）疊印在 レ 上
    return out


def words(chars, cols, y0, y1, tol, font=None):
    """某一帶高度內，各欄的文字（先上後下、先左後右）"""
    out = defaultdict(list)
    for x, y, ch, f, size, vertical in chars:
        if y0 < y <= y1 and (font is None or f.startswith(font)) and cols[0] - tol < x < cols[-1] + tol:
            c = nearest(cols, x, tol)
            if c is not None:
                out[c].append((round(y), x, ch))
    return {c: "".join(ch for *_, ch in sorted(v)) for c, v in out.items()}


def main_page(pdf, pn, direction, day):
    chars = pdf.chars(pdf.doc[pn - 1])
    numbers = [c for c in chars if c[3].startswith("Step600") and not c[5] and c[1] < 95]
    left = min(c[0] for c in numbers) - 5
    rows, before, after = find_rows(chars, template(_DOWN if direction == "down" else _UP), left, pn)
    ys = [y for y, *_ in rows]
    cols = find_columns(chars, left, ys[0], ys[-1])
    tol = min(b - a for a, b in zip(cols, cols[1:])) / 2
    grid = cell_grid(chars, cols, ys, tol)
    num_rows = sorted({round(c[1]) for c in chars if c[0] < left and c[2] == "号" and c[1] < ys[0]})
    ny = num_rows[-1]
    num = words(chars, cols, ny - 4, ny + 4, tol)
    first = words(chars, cols, num_rows[0] - 4, num_rows[0] + 4, tol) if direction == "down" else {}
    tail = {}
    if direction == "up":
        ty = [round(c[1]) for c in chars if c[0] < left and c[2] == "号" and c[1] > ys[-1]]
        tail = words(chars, cols, ty[0] - 4, ty[0] + 4, tol)
    kinds = words([c for c in chars if c[2] in TYPES], cols, ny + 4, ys[0] - 20, tol)
    dest = words([c for c in chars if c[2] not in TYPES and c[3][:3] in ("Ryu", "Fut", "Got")], cols, ny + 12, ys[0] - 14, tol)
    marks = words([c for c in chars if c[2] in ("から", "以下")], cols, ys[0], ys[-1], tol)
    out = []
    for c in range(len(cols)):
        cells = [grid.get((c, r), "") for r in range(len(rows))]
        if not any(re.search(r"\d", v) for v in cells):
            if num.get(c, "").strip("↓"):
                print(f"  ⚠️ 第 {pn} 頁第 {c + 1} 欄有車次 {num[c]} 卻沒有時刻")
            continue
        out.append({"page": pn, "col": c + 1, "day": day, "dir": direction, "no": num.get(c, ""), "no_toei": first.get(c, "") or tail.get(c, ""),
                    "type": kinds.get(c, ""), "dest": dest.get(c, ""), "mark": marks.get(c, ""),
                    "t": [[st, m, v] for (_, st, m), v in zip(rows, cells) if v and v != "…"]})
    return out


def daishi_page(pdf, pn, day):
    """大師線：一頁分成好幾塊，每塊 7 站"""
    chars = pdf.chars(pdf.doc[pn - 1])
    heads = sorted({round(c[1], 1) for c in chars if c[2] == "号" and c[0] < 130})
    out = []
    for i, hy in enumerate(heads):
        block = [c for c in chars if hy - 4 < c[1] < (heads[i + 1] - 4 if i + 1 < len(heads) else 705)]
        nums = [c for c in block if c[3].startswith("Step600") and abs(c[1] - hy) < 4]
        left = min(c[0] for c in nums) - 5
        labels = "".join(c[2] for c in sorted(block, key=lambda c: (round(c[1]), c[0])) if c[0] < left)
        down = labels.find("港町") < labels.find("大師橋")
        rows, *_ = find_rows(block, template(_DAISHI if down else _DAISHI_UP), left, pn)
        ys = [y for y, *_ in rows]
        xs = []
        for c in sorted(c[0] for c in block if c[3].startswith("Zikoku") and c[0] > left and abs(c[1] - ys[1]) < 3):
            if xs and c - xs[-1][-1] < 4.5:
                xs[-1].append(c)
            else:
                xs.append([c])
        cols = [(g[0] + g[-1]) / 2 for g in xs]
        tol = min(b - a for a, b in zip(cols, cols[1:])) / 2 if len(cols) > 1 else 7
        grid = cell_grid([c for c in block if c[2] != "…"], cols, ys, tol)      # 班次之間夾著「…」空欄
        num = words(nums, cols, hy - 4, hy + 4, tol)
        for c in range(len(cols)):
            out.append({"page": pn, "col": c + 1, "day": day, "dir": "down" if down else "up", "no": num.get(c, ""), "no_toei": "", "type": "",
                        "dest": "", "mark": "", "t": [[st, m, grid.get((c, r), "")] for r, (_, st, m) in enumerate(rows)]})
    return out


def main():
    if len(sys.argv) > 1:
        data = Path(sys.argv[1]).read_bytes()
    else:
        import requests
        data = requests.get(URL, timeout=120).content
    pdf = Pdf(data)
    columns, pages = [], Counter()
    day = None
    for pn in range(1, len(pdf.doc) + 1):
        text = pdf.doc[pn - 1].get_text()
        head = "".join(re.findall(r"[^\s]", text))
        if "記号の説明" in head or "全線時刻表" in head:
            continue
        chars = pdf.chars(pdf.doc[pn - 1])
        big = "".join(c[2] for c in sorted(chars, key=lambda c: (c[1], c[0])) if c[4] > 9)      # 頁側的標題
        if "用" not in big:
            continue
        day = "holiday" if "休" in big else "weekday"
        if "連" in big and "絡" in big:
            kind = "connection"            # 都営・京成・北総的連絡時刻，不使用
        elif "師" in big:
            kind = "daishi"
            columns += daishi_page(pdf, pn, day)
        else:
            kind = "down" if "下り" in "".join(c[2] for c in chars if c[4] > 20) else "up"
            columns += main_page(pdf, pn, kind, day)
        pages[day, kind] += 1
    print("頁數", dict(pages))
    if pdf.unknown:
        raise SystemExit(f"沒看過的字形：{pdf.unknown}")
    print(len(columns), "欄", Counter((c["day"], c["dir"]) for c in columns), Counter(c["type"] for c in columns))
    (RAW_DIR / "raw_timetable.json").write_text(
        "[\n" + ",\n".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in columns) + "\n]", encoding="utf-8")


if __name__ == "__main__":
    main()
