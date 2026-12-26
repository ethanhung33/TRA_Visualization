#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
through_types.py — 跨公司直通車：各區間標成在那一段實際的種別（各駅停車→急行）

都營、Metro 的時刻表把「進入下一家公司之後的種別」標在自家區間：三田線往目黒的「急行」在三田線內每站都停，
反方向從東急急行開來的車卻標各駅停車，看起來像只有單向有急行。這裡在各系統轉換完之後：
1. 自家區間每站都停的車 → type 改成各駅停車，原本的標示留在 label（重跑時從 label 還原，結果不變）。
2. 他社區間的種別查那家公司的成品班表（停靠時刻配對）；還沒收錄的公司，用步驟 1 的 label 推得出來才填。
3. 沿途種別不只一種時，依行駛順序把 [種別, 公司簡稱] 寫進 _types（面板標題「急行（東急） – 各駅停車 813K」）；
   畫線、篩選仍用自家區間的 type。簡稱取自 setting.json 的 short_name；自家沒有的種別，顏色寫在 through_color。

用法：py tools/through_types.py        # SYSTEMS 內任一系統重轉後都要重跑；可重複執行
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1] / "data/Japan"
SYSTEMS = ["Toei", "Tokyo_Metro", "Tokyu", "Keikyu", "Keisei", "Keio", "Odakyu", "Tobu", "Seibu"]
ANNOUNCES = {"Toei", "Tokyo_Metro"}           # 時刻表標的是下一家公司的種別
LOCAL = "各駅停車"
# JR 的普通車細分成「常磐線各駅停車」等線名，不是種別；接到 Metro 的都是各停（特急與有列車名的快速照原樣）
FIXED = {"JR_East": LOCAL}
# 沒有 setting.json 的公司，標題上的簡稱（省略＝去掉「電鉄／鉄道」）
SHORT = {"JR東日本": "JR", "JR東海": "JR", "相模鉄道": "相鉄"}
MIN_STOPS, MIN_SHARE = 2, 0.6                 # 配對門檻：相符的停靠站數、佔他社區間停靠站的比例


def plain(name):
    return name.replace("ヶ", "ケ").replace("簞", "箪")


def short_name(name):
    return SHORT.get(name) or re.sub(r"(電鉄|鉄道)$", "", name)


def same_kind(a, b):
    """各家叫法不同、其實相同的種別"""
    def canon(x):
        return LOCAL if x == "普通" else "ロマンスカー" if x.startswith("特急メトロ") or x == "特急ロマンスカー" else x
    return canon(a) == canon(b)


class System:
    def __init__(self, key, day):
        self.key = key
        base = ROOT / key / "json"
        topo = json.loads((base / "topology.json").read_text(encoding="utf-8"))
        setting = json.loads((base / "setting.json").read_text(encoding="utf-8"))
        self.short = setting.get("short_name")
        self.colors = set(setting.get("through_color") or {})
        for k, v in setting["train_color"].items():
            self.colors |= set(v) if isinstance(v, dict) else {k}
        self.names = {s["id"]: plain(s["name"]) for g in topo["segments"] for s in g["stations"]}
        self.path = base / "timetable" / f"timetable_{day}.json"
        self.text = self.path.read_text(encoding="utf-8")
        self.trains = json.loads(self.text)
        self.by_no = {t["no"]: i for i, t in enumerate(self.trains)}
        self.at = defaultdict(set)            # (站名, 分) → 停靠的車
        for i, t in enumerate(self.trains):
            for g in t["segments"]:
                if not g.get("is_other"):
                    for j, sid in enumerate(g["s"]):
                        if g["v"][j] != 2:
                            for tt in g["t"][2 * j:2 * j + 2]:
                                self.at[self.names[sid], round(tt) % 1440].add(i)

    def own_kind(self, t):
        """→ (自家區間的種別, 時刻表標的種別)"""
        label = t.get("label", t["type"])
        if self.key in FIXED and not re.match("特急|快速.", label):
            return FIXED[self.key], None
        stops_all = not any(2 in g["v"] for g in t["segments"] if not g.get("is_other"))
        return (LOCAL if self.key in ANNOUNCES and stops_all else label), label

    def find(self, other, seg):
        """other 的他社區間 seg 在本系統是哪幾班（途中換種別的車有好幾段，依時刻排）"""
        hits, n = Counter(), 0
        for j, sid in enumerate(seg["s"]):
            if seg["v"][j] == 2:
                continue
            n += 1
            name, tt = other.names.get(sid, plain(sid)), round(seg["t"][2 * j + 1])
            hits.update(set().union(*(self.at.get((name, (tt + d) % 1440), ()) for d in (-1, 0, 1))))
        if not hits:
            return []
        chain, todo = set(), [hits.most_common(1)[0][0]]
        while todo:                                # 沿直通標記找齊同一班車的其他段
            i = todo.pop()
            if i in chain or hits[i] < MIN_STOPS:
                continue
            chain.add(i)
            todo += [self.by_no[c["train_id"]] for c in self.trains[i].get("coupled_with") or []
                     if c.get("action") == "direct" and c["train_id"] in self.by_no]
        if sum(hits[i] for i in chain) < MIN_SHARE * n:
            return []
        return sorted(chain, key=lambda i: self.trains[i]["segments"][0]["t"][0])


def journey(kinds):
    """[(種別, 公司, 是否自家)] → 去掉相鄰同種別；叫法與公司用自家的，再來是離自家近的"""
    out, seen = [], False
    for kind, company, own in kinds:
        if not out or not same_kind(out[-1][0], kind):
            out.append([kind, company])
        elif not seen:
            out[-1] = [kind, company]
        seen = seen or own
    return out


def run(day):
    systems = {k: System(k, day) for k in SYSTEMS + ["JR_East", "JR_Central"]}
    own = {k: [s.own_kind(t) for t in s.trains] for k, s in systems.items()}
    found = {}                                     # (系統, 車, 段) → (對方系統, [對方的車])
    guess = {}                                     # (系統, 車, 段) → 由 label 推得的種別（未收錄的公司）
    relabel, missing = Counter(), Counter()
    for k in SYSTEMS:
        s = systems[k]
        for i, t in enumerate(s.trains):
            kind, label = own[k][i]
            segs = t["segments"]
            if kind != label:
                relabel[k, "+".join(g["id"] for g in segs if not g.get("is_other")), label] += 1
            last = max((j for j, g in enumerate(segs) if not g.get("is_other")), default=len(segs))
            for j, g in enumerate(segs):
                if not g.get("is_other"):
                    continue
                other = g.get("system_path", "").rstrip("/").split("/")[-1]
                if other in systems:
                    hit = systems[other].find(s, g)
                    if hit:
                        found[k, i, j] = (other, hit)
                    else:
                        missing[k, g["system_name"]] += 1
                elif j == last + 1 and kind != label:
                    guess[k, i, j] = label
    done, shown, uncolored = Counter(), Counter(), Counter()
    for k in SYSTEMS:
        s = systems[k]
        for i, t in enumerate(s.trains):
            kinds, segs = [], t["segments"]
            for j, g in enumerate(segs):
                if not g.get("is_other"):
                    kinds.append((own[k][i][0], s.short, True))
                    continue
                company = short_name(g["system_name"])
                if (k, i, j) in found:
                    other, hit = found[k, i, j]
                    kinds += [(own[other][x][0], systems[other].short or company, False) for x in hit]
                elif (k, i, j) in guess:
                    kinds.append((guess[k, i, j], company, False))
                else:                              # 未收錄的公司：隔壁那家的紀錄有沒有推得出來
                    for jj in (j - 1, j + 1):
                        other, hit = found.get((k, i, jj), (None, []))
                        kinds += [(v, company, False) for (a, b, c), v in ((q, guess.get(q)) for x in hit
                                  for q in ((other, x, y) for y in range(len(systems[other].trains[x]["segments"]))))
                                  if v and systems[a].trains[b]["segments"][c]["system_name"] == g["system_name"]]
            kind, label = own[k][i]
            t.pop("label", None)
            t.pop("_types", None)
            t["type"] = kind
            if kind != label:
                t["label"] = label
                done[k] += 1
            path = journey(kinds)
            if len(path) > 1:
                t["_types"] = path
                shown[k, "→".join(f"{x}({c})" for x, c in path)] += 1
                uncolored.update((k, x) for x, _ in path if x not in s.colors)
        compact = '": ' not in s.text[:400]
        s.path.write_text(json.dumps(s.trains, ensure_ascii=False, separators=(",", ":") if compact else None), encoding="utf-8")
    print(f"■ {day}｜改成各駅停車 {dict(done)}｜對方班表找不到 {dict(missing)}｜沒有顏色的種別 {dict(uncolored)}")
    return relabel, shown


def main():
    for day in ("weekday", "holiday"):
        relabel, shown = run(day)
        for k, n in relabel.most_common():
            print("  改標", *k, n)
        total = Counter()
        for (k, _), n in shown.items():
            total[k] += n
        print("  有兩種以上種別", dict(total))
        for k, n in shown.most_common(None if "-v" in sys.argv else 12):
            print("   ", *k, n)


if __name__ == "__main__":
    main()
