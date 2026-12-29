# -*- coding: utf-8 -*-
"""
tdx.py — TDX（運輸資料流通服務）捷運資料：下載與「站別時刻表 → 一班一班的車」

TDX 的捷運時刻表是站別的：某站、往某終點、幾點幾分有車，沒有車次。這裡依「同方向、同終點、同停站模式」
把相鄰停靠站的時刻一一對上，串成列車：
  - 下一站的時刻要落在「站間行駛時間」前 EARLY 分～後 LATE 分之內，由早到晚依序配對、不交叉
  - 對不上前一站的，就是從這站開出（首班車常從中途站發車）
  - 對不上後一站的，看後面有沒有剛好在行駛時間後開出的（首班車跳過幾站，資料卻標成每站停）；都沒有就在那裡結束並警告
  - 到站時刻用資料裡的；沒有的話是前站發車＋行駛時間，但不晚於本站發車
需要環境變數 TDX_CLIENT_ID、TDX_CLIENT_SECRET（TDX 會員中心的 API 金鑰）。
"""
import json
import os
import sys
import time

import requests

TOKEN_URL = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
API = "https://tdx.transportdata.tw/api/basic/v2/Rail/Metro"
EARLY, LATE = 2, 9
DAY_START = 240          # 4:00 以前算前一天的深夜


def download(operator, raw_dir, datasets=("StationOfLine", "Station", "StationTimeTable", "S2STravelTime")):
    """抓一家捷運的資料存進 raw_dir/raw_<資料集>.json；全部成功才寫檔"""
    cid, secret = os.environ.get("TDX_CLIENT_ID"), os.environ.get("TDX_CLIENT_SECRET")
    if not (cid and secret):
        sys.exit("❌ 需要環境變數 TDX_CLIENT_ID、TDX_CLIENT_SECRET（TDX 會員中心的 API 金鑰）")
    r = requests.post(TOKEN_URL, timeout=30, data={
        "grant_type": "client_credentials", "client_id": cid, "client_secret": secret})
    r.raise_for_status()
    head = {"Authorization": f"Bearer {r.json()['access_token']}"}
    got = {}
    for name in datasets:
        for _ in range(4):
            r = requests.get(f"{API}/{name}/{operator}?%24format=JSON", headers=head, timeout=60)
            if r.status_code != 429:
                break
            time.sleep(20)           # 每分鐘的次數上限
        r.raise_for_status()
        got[name] = r.json()
        if not got[name]:
            sys.exit(f"❌ {operator} {name} 沒有資料，不寫檔")
        time.sleep(2)
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, data in got.items():
        (raw_dir / f"raw_{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"📥 {operator} {name}：{len(data)} 筆")


def minutes(hhmm):
    h, m = map(int, hhmm.split(":")[:2])
    t = h * 60 + m
    return t + 1440 if t < DAY_START else t


def match(deps, nexts, run, early=EARLY, late=LATE):
    """前站發車 deps、後站發車 nexts（皆已排序）→ [(i, j)]。不交叉，配對最多者優先，其次與常見的行駛時間最接近"""
    n, m = len(deps), len(nexts)
    best = [[(0, 0)] * (m + 1) for _ in range(n + 1)]
    ok = lambda i, j: run - early <= nexts[j] - deps[i] <= run + late
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            best[i][j] = max(best[i + 1][j], best[i][j + 1])
            if ok(i, j):
                c, p = best[i + 1][j + 1]
                best[i][j] = max(best[i][j], (c + 1, p - abs(nexts[j] - deps[i] - run)))
    pairs, i, j = [], 0, 0
    while i < n and j < m:
        if ok(i, j):
            c, p = best[i + 1][j + 1]
            if best[i][j] == (c + 1, p - abs(nexts[j] - deps[i] - run)):
                pairs.append((i, j)); i += 1; j += 1
                continue
        if best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    return pairs


def chain(stops, deps, dest, run, label="", dwell=lambda st: 0, early=EARLY, late=LATE):
    """dwell(st)：停車分鐘；班距只有兩三分鐘的線要給 dwell 並縮小 early、late，才不會配到前後一班
    stops：依行駛方向的停靠站；deps：站 → {發車: 到站或 None}；run(a, b)：行駛分鐘 → [[(站, 到, 發), …], …]"""
    def arrive(c, st, t, gap):
        a = deps[st][t]
        return a if a is not None and c[-1][2] < a <= t else min(t, c[-1][2] + gap)

    done, broken, open_ = [], [], []                  # open_：還沒到終點的車，依最後一站的發車時刻排序
    prev = None
    for st in stops:
        times = sorted(deps[st])
        if prev is None:
            open_ = [[(st, t, t)] for t in times]
        else:
            gap = run(prev, st)
            pairs = match([c[-1][2] for c in open_], times, gap + dwell(st), early, late)
            left, right = {i for i, _ in pairs}, {j for _, j in pairs}
            nxt = []
            for i, j in pairs:
                c, t = open_[i], times[j]
                nxt.append(c + [(st, arrive(c, st, t, gap), t)])
            for i, c in enumerate(open_):
                if i not in left:
                    broken.append(c)
            nxt += [[(st, t, t)] for j, t in enumerate(times) if j not in right]
            open_ = sorted(nxt, key=lambda c: c[-1][2])
        prev = st
    for c in open_:
        t = c[-1][2] + run(prev, dest)
        done.append(c + [(dest, t, t)])
    pos = {st: i for i, st in enumerate(stops)}
    for c in sorted(broken, key=lambda c: -pos[c[-1][0]]):          # 從後面的站往前接，才能連續接好幾截
        st, _, t = c[-1]
        rest = [d for d in done if pos[d[0][0]] > pos[st] and abs(d[0][2] - t - run(st, d[0][0])) <= EARLY]
        clock = f"{label}：{st} {t // 60:02d}:{t % 60:02d}"
        if rest:
            d = min(rest, key=lambda d: pos[d[0][0]])
            done.remove(d)
            to, _, dep = d[0]
            print(f"   ↪ {clock} 之後直達 {to}")
            done.append(c + [(to, arrive(c, to, dep, run(st, to)), dep)] + d[1:])
        else:
            print(f"   ⚠️ {clock} 發車後接不到下一站")
            done.append(c)
    return [c for c in done if len(c) > 1]
