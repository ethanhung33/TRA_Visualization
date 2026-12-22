#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parse_pdf.py — 名鐵官方「路線別時刻表」PDF 的版面解析（給 timetable.py 用）

只依賴 poppler 的 `pdftotext -bbox`（逐字座標），不依賴表格線。版面規則：
- 一頁 1~3 張表；一張表由上而下是 [列車番号/種別/行先/(前のページ)/(始発)] + 車站列 +
  （可再接一段子表頭與車站列）+ [終着/記事/次のページ]。
- 一欄＝一班車。子表頭出現新番号（或沒番号但有種別）→ 該欄換成另一班車；
  空白或「↓」→ 同一班車接續。
- 儲存格：數字＝時刻；ﾚ（或蓋在上面的 μS／一部 字樣）＝通過；…＝不經過；||＝走另一支線；
  ＝＝＝已終點。
- 站名標籤與單一列同高 → 該列；夾在兩列中間 → 上列「着」、下列「発」。
  不讀「着/発/〃」欄，因為改版檔 (kai_*TA_W2) 的標籤在右側且沒有這一欄。
"""
import re
import html
from collections import defaultdict

WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')
GAIJI = str.maketrans({"\ue016": "巽"})        # 外字（巽ケ丘）
FILLER = {"…", "||", "==", "=", "|", "ﾚ", "レ"}
META = {"列車番号": "no", "種別": "type", "行先": "dest", "前のページ": "prev",
        "始発": "origin", "終着": "terminal", "記事": "note", "次のページ": "next"}


def is_cell(t):
    return t in FILLER or re.fullmatch(r"\d{3,4}", t) is not None


def cluster(values, gap):
    """一維聚類，回傳各群中心。"""
    groups = []
    for v in sorted(values):
        if groups and v - groups[-1][-1] <= gap:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [sum(g) / len(g) for g in groups]


def join_fragments(words):
    """粗體欄（特急・μSKY）的數字會被逐字拆成獨立 word → 同列緊鄰的碎片併回。"""
    out = []
    for w in sorted((w for w in words if re.fullmatch(r"[\d=|]+", w[4])), key=lambda w: (round(w[1]), w[2])):
        p = out[-1] if out else None
        if p and abs(p[1] - w[1]) < 1 and -1.5 < w[2] - p[3] < 0.5 and len(p[4] + w[4]) <= 4:
            out[-1] = ((p[2] + w[3]) / 2, p[1], p[2], w[3], p[4] + w[4])
        else:
            out.append(w)
    return out + [w for w in words if not re.fullmatch(r"[\d=|]+", w[4])]


def nearest(centers, v):
    i = min(range(len(centers)), key=lambda k: abs(centers[k] - v))
    return i, abs(centers[i] - v)


def parse_page(page_html, src, problems):
    """回傳 [{no, type, dest, origin, terminal, note, stops:[[站, arr, dep]]}]；通過站的 arr/dep 為 None"""
    words = []
    for a, b, c, d, t in WORD.findall(page_html):
        a, b, c, d = map(float, (a, b, c, d))
        words.append(((a + c) / 2, (b + d) / 2, a, c, html.unescape(t).strip().translate(GAIJI)))
    words = join_fragments(words)

    # 標籤欄：以表頭「列 車 番 号」四個散開的單字定位（左頁在左、部分頁在右）
    box = None
    for w in words:
        if w[4] == "列":
            same = [v for v in words if abs(v[1] - w[1]) < 1 and 0 < v[0] - w[0] < 75 and v[4] == "号"]
            if same:
                box = (w[2] - 3, same[0][3] + 3)
                break
    dots = [w for w in words if is_cell(w[4]) and box and not box[0] < w[0] < box[1]]
    if not dots:                       # 空白頁
        return []
    # 欄：「…／時刻／ﾚ」的 x 中心
    cols = cluster([w[0] for w in dots], 4)
    support = defaultdict(int)
    for w in dots:
        support[nearest(cols, w[0])[0]] += 1
    cols = [c for i, c in enumerate(cols) if support[i] >= 2]
    if not cols:
        if len(dots) > 2:
            problems.append(f"{src}: 沒有任何時刻欄（{len(dots)} 個零星儲存格）")
        return []
    pitch = min([b - a for a, b in zip(cols, cols[1:])] + [18.6])
    lo, hi = cols[0] - pitch / 2, cols[-1] + pitch / 2
    lab = [w for w in words if box[0] < w[0] < box[1]]

    labels = []         # (y, text)
    for y in cluster([w[1] for w in lab], 1.2):
        ws = sorted(w for w in lab if abs(w[1] - y) <= 1.6)
        txt = "".join(w[4] for w in ws).replace(" ", "")
        core = txt if txt in META else re.sub(r"[着発〃]", "", txt)
        if core:
            labels.append((y, core))
    # 終着/始発 的「着」「発」在標記欄，y 略有差時會被拆開
    labels = [(y, {"終": "終着", "始": "始発"}.get(t, t)) for y, t in labels]
    meta_y = [(y, META[t]) for y, t in labels if t in META]
    st_labels = [(y, t) for y, t in labels if t not in META]

    # 車站列：至少半數欄位有儲存格的 y，且不是番号/始発/終着/頁碼列
    body = [w for w in dots if lo < w[0] < hi]
    rows = []
    for y in cluster([w[1] for w in body], 1.2):
        n = sum(1 for w in body if abs(w[1] - y) <= 1.6)
        if any(abs(y - my) < 3.5 for my, _ in meta_y):
            continue
        rows.append((y, n))
    ry = [y for y, _ in rows]
    row_station = {}
    for y, name in st_labels:
        if not ry:
            break
        if min(abs(r - y) for r in ry) > 12:
            continue                   # 整張空白的表
        near = sorted((abs(r - y), i) for i, r in enumerate(ry))[:2]
        if near[0][0] <= 2.2:
            row_station[near[0][1]] = (name, "one")
        elif len(near) == 2 and near[1][0] <= 7.5:
            i, j = sorted((near[0][1], near[1][1]))
            row_station[i], row_station[j] = (name, "arr"), (name, "dep")
        else:
            if name not in ("平日", "休日", "土・休日") and not name.startswith("※"):
                problems.append(f"{src}: 標籤「{name}」y={y:.1f} 找不到列")
    for i, (y, n) in enumerate(rows):
        above = [k for my, k in meta_y if my < y]
        if i not in row_station and n >= 3 and not (above and above[-1] == "origin" and
                                                    y - max(my for my, _ in meta_y if my < y) < 10):
            problems.append(f"{src}: y={y:.1f} 的列（{n} 格）沒有站名")

    # 逐列由上而下走
    events = [(y, "meta", k) for y, k in meta_y] + [(ry[i], "row", i) for i in row_station]
    events.sort()
    cell = defaultdict(list)
    for w in body:
        i, d = nearest(ry, w[1]) if ry else (None, 99)
        if d <= 1.6:
            cell[(i, nearest(cols, w[0])[0])].append(w[4])
    inside = [w for w in words if lo < w[0] < hi]

    def zone(kind, y, c):
        """表頭/表尾儲存格的文字（可能多行）：以該列上下界（相鄰事件中點）取字。"""
        idx = next(i for i, e in enumerate(events) if e[0] == y and e[2] == kind)
        nxt = events[idx + 1][0] if idx + 1 < len(events) else y + 45
        prv = events[idx - 1][0] if idx else y - 12
        if kind == "note":       # 記事：文字靠上，從前一列底下開始
            top, bot = prv + 3.5, min(nxt - 3, y + 30)
            if idx + 1 < len(events) and events[idx + 1][2] not in ("next",):
                bot = y + 25
        else:
            top, bot = max((prv + y) / 2, y - 14), min((nxt + y) / 2, y + 14)
        x0, x1 = cols[c] - pitch / 2, cols[c] + pitch / 2
        ws = [w for w in inside if x0 <= w[0] < x1 and top <= w[1] <= bot]
        ws.sort(key=lambda w: (round(w[1]), w[0]))
        return ws

    trains, cur = [], [None] * len(cols)

    def flush(c):
        if cur[c] and any(s[1] is not None or s[2] is not None for s in cur[c]["stops"]):
            trains.append(cur[c])
        cur[c] = None

    pending = None
    for y, kind, val in events:
        if kind == "meta":
            texts = ["".join(w[4] for w in zone(val, y, c)) for c in range(len(cols))]
            if val == "no":
                pending = {"no": texts, "type": [""] * len(cols), "dest": [""] * len(cols),
                           "origin": [""] * len(cols)}
            elif val in ("type", "dest", "origin") and pending:
                pending[val] = texts
            elif val == "terminal":
                for c in range(len(cols)):
                    if cur[c]:
                        cur[c]["terminal"] = texts[c]
            elif val == "note":
                for c in range(len(cols)):
                    if cur[c]:
                        cur[c]["note"] = texts[c]
                    flush(c)
            continue
        if pending:
            for c in range(len(cols)):
                no, ty = pending["no"][c], pending["type"][c]
                if (no and no != "↓") or (ty and ty != "↓"):
                    flush(c)
                    cur[c] = {"no": no, "type": ty, "dest": pending["dest"][c],
                              "origin": pending["origin"][c], "terminal": "", "note": "",
                              "src": src, "stops": []}
            pending = None
        name, role = row_station[val]
        for c in range(len(cols)):
            v = "".join(sorted(set(cell.get((val, c), []))))
            tr = cur[c]
            if re.fullmatch(r"\d{3,4}", v):
                if tr is None:
                    problems.append(f"{src}: 欄{c} {name} {v} 沒有所屬列車")
                    continue
                m = int(v[:-2]) * 60 + int(v[-2:])
                if m < 180:
                    m += 1440
                st = next((s for s in tr["stops"] if s[0] == name), None)
                if st is None:
                    tr["stops"].append([name, m if role != "dep" else None, m if role != "arr" else None])
                else:                                   # 同站第二列（発）或跨子表重複列出
                    st[1] = min(x for x in (st[1], m) if x is not None) if role != "dep" else st[1]
                    st[2] = max(x for x in (st[2], m) if x is not None) if role != "arr" else st[2]
            elif tr is not None and (v in ("ﾚ", "レ") or v == ""):
                if all(s[0] != name for s in tr["stops"]):
                    tr["stops"].append([name, None, None])   # 空白＝被「一部／μS」字樣蓋住的 ﾚ
    for c in range(len(cols)):
        flush(c)
    for tr in trains:
        for s in tr["stops"]:              # 只列一個時刻 → 着＝発；兩者皆 None ＝ 通過
            s[1] = s[2] if s[1] is None else s[1]
            s[2] = s[1] if s[2] is None else s[2]
        while tr["stops"][-1][1] is None:
            tr["stops"].pop()
        while tr["stops"][0][1] is None:
            tr["stops"].pop(0)
    return trains


def parse_footnotes(page_html):
    """頁尾「※1津島で760列車に併結」→ {"1": ("津島", "760")}"""
    ws = sorted((round(float(b)), float(a), html.unescape(t)) for a, b, _, _, t in WORD.findall(page_html))
    text = "".join(t for _, _, t in ws)
    return {n: (sta, no) for n, sta, no in re.findall(r"※(\d+)([^※\d]+?)で(\d+[A-Z]?)列車に併結", text)}


def parse_bbox(text, src):
    problems, trains = [], []
    for i, page in enumerate(text.split("<page ")[1:], 1):
        found = parse_page(page, f"{src}#{i}", problems)
        foot = parse_footnotes(page)
        for tr in found:
            m = re.search(r"※(\d+)", tr["note"])
            if m:
                if m.group(1) in foot:
                    tr["merge"] = foot[m.group(1)]
                else:
                    problems.append(f"{src}#{i}: {tr['no']} 的註腳 ※{m.group(1)} 找不到")
        trains += found
    return trains, problems
