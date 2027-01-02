# -*- coding: utf-8 -*-
"""
產生首頁「觀光列車」分頁的資料：data/Japan/tourist_spec.json（手寫清單）→ data/Japan/tourist.json

    py tools/build_tourist.py            # 需要本機的 JSON 班表（沒有就先 py tools/pack_timetable.py --unpack）

觀光列車的行駛日改了（tourist_trains.json）、重轉了班表、或清單有增減時要重跑。輸出的每種列車：
- name、route、color、path（主要系統）、tour_only（整團行程才有）
- days：行駛日。dates＝逐日列出的；weekday／holiday＝平日／假日都開，值是停駛日清單。規則與 core.js 的 dayFilter 一致
- calendar：判斷假日用的國定假日清單
- lines：運行圖的路線（格式同 view preset），放全部行駛日走過的區間；整團行程改用 routes＋by_day，一天一份。
  整團行程當天的區間排不成一條時，改照行駛順序排（follow）：走兩次的路段出現兩次，各段以 train 標明只給哪一筆車次畫、stops 列出停靠站；
  idle 是兩筆之間沒有時刻的回送，只為了讓縱軸連續
- compose、station_links（跨公司才有）：臨時組合要用的各家路段，以及要併成同一站的境界站（格式同 setting.json）
- image（選用）：卡片的圖片。原圖放 data/Japan/raw/tourist/<列車名稱>.jpg（png、webp 也可，不提交），這裡裁成 16:9、縮小後
  存到 data/Japan/tourist_images/（要提交）。預設取正中間；車被裁到或太小時，在 tourist_spec.json 寫
  "image_crop": [x, y, 放大倍率]，x、y 是取景中心在原圖的位置（0～1，左上角是 0, 0），超出邊界會自動推回來
"""
import datetime
import hashlib
import heapq
import json
import os
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JAPAN = os.path.join(ROOT, 'data', 'Japan')
cache = {}


def load(*parts):
    p = os.path.join(JAPAN, *parts)
    if p not in cache:
        with open(p, encoding='utf-8') as f:
            cache[p] = json.load(f)
    return cache[p]


def trains_of(system, types):
    """[(檔案種類 weekday/holiday/all, 車次)]"""
    single = load(system, 'json', 'setting.json')['data_fetch_strategy'] == 'SINGLE_FILE'
    out = []
    for kind in (['all'] if single else ['weekday', 'holiday']):
        data = load(system, 'json', 'timetable', f'timetable_{kind}.json')
        out += [(kind, t) for t in (data if isinstance(data, list) else data['trains']) if t.get('type') in types]
    return out


def color_of(system, types):
    groups = load(system, 'json', 'setting.json').get('train_color', {})
    flat = {}
    for k, v in groups.items():
        flat.update({k: v} if isinstance(v, list) else v)
    return next((flat[t][:2] for t in types if t in flat), None)


def kind_of_day(system):
    """日期 → 讀平日檔還是假日檔（同 core.js）"""
    calendar = load(system, 'json', 'setting.json').get('holiday_calendar')
    holidays = set(load(os.path.relpath(os.path.join(ROOT, calendar), JAPAN))) if calendar else set()

    def kind_of(d):
        return 'holiday' if d in holidays or datetime.date.fromisoformat(d).weekday() >= 5 else 'weekday'
    return kind_of


def days_of(system, found):
    if found[0][0] == 'all':        # 全年一份的系統：休園日等寫在可用日期清單
        return {'dates': load(system, 'json', 'available_dates.json')}
    kind_of = kind_of_day(system)
    dates, days = set(), {}
    for kind, t in found:
        if t.get('operation') == 'irregular' and 'dates' in t:
            dates |= {d for d in t['dates'] if kind_of(d) == kind}     # 那天不讀這個檔，寫了也不會開
        elif t.get('operation') != 'irregular':
            off = set(t.get('exclude_dates') or [])
            days[kind] = days[kind] & off if kind in days else off      # 全部的車都停才算停駛
    out = {k: sorted(v) for k, v in days.items()}
    if dates:
        out['dates'] = sorted(dates)
    return out


def segments_of(system):
    return {seg['id']: seg['stations'] for seg in load(system, 'json', 'topology.json')['segments']}


def network_of(systems):
    """列出的各家合成一張圖：站 → [(里程, 下一站, 區間)]；站以 (系統, 站 id) 表示，可轉乘的同名站以 0 里程相連"""
    key = ('network', *systems)
    if key not in cache:
        used = [(s, line) for s in systems for line in segments_of(s)]
        links = links_of(used)
        graph, where = {}, {}
        for s, line in used:
            row = [(links.get(f"{s}/{st['id']}", f"{s}/{st['id']}"), st['km'], st['name']) for st in segments_of(s)[line]]
            for i, (sid, _, name) in enumerate(row):
                where.setdefault((s, name), sid)
                where.setdefault((s, line), {}).setdefault(sid, []).append(i)
            for i in range(len(row) - 1):
                km = abs(row[i + 1][1] - row[i][1])
                graph.setdefault(row[i][0], []).append((km, row[i + 1][0], (s, line, i, i + 1)))
                graph.setdefault(row[i + 1][0], []).append((km, row[i][0], (s, line, i + 1, i)))
        cache[key] = graph, where, links
    return cache[key]


def shortest(graph, a, b):
    """a → b 里程最短的區間（途中換路段多算 1 km，免得並行的路段換來換去）；接不到是 None"""
    heap, done, n = [(0, 0, a, None, ())], set(), 0
    while heap:
        cost, _, x, line, path = heapq.heappop(heap)
        if x == b:
            out = []
            while path:
                path, step = path
                out.append(step)
            return out[::-1]
        if (x, line) in done:
            continue
        done.add((x, line))
        for km, y, step in graph.get(x, []):
            n += 1
            heapq.heappush(heap, (cost + km + (line is not None and line != step[:2]), n, y, step[:2], (path, step)))
    return None


def steps_of(system, systems, train):
    """一班車走過的區間 [(系統, 路段, 索引, 索引)]。班表會省略通過的站與路段，照最短的路補上（前端畫線時也會補）"""
    graph, where, links = network_of(systems)
    names = {st['id']: st['name'] for line in segments_of(system).values() for st in line}
    out, last = [], None
    for seg in train['segments']:
        line = None
        if seg.get('is_other'):     # 他社區間：站名（境界站可能是自家站碼）
            other = (seg.get('system_path') or '').rstrip('/').split('/')[-1]
            if other not in systems:
                last = None         # 沒收錄的公司：斷開
                continue
            stops = [where.get((other, names.get(x, x))) for x in seg['s']]
        else:
            line = where[(system, seg['id'])]
            stops = [links.get(f'{system}/{x}', f'{system}/{x}') for x in seg['s']]
        if None in stops:
            print(f"⚠️  {train['type']}：對方的拓樸沒有 {[x for x, y in zip(seg['s'], stops) if y is None]}")
        for a, b in zip([last, *stops], stops):
            if a is None or b is None or a == b:
                continue
            if line and a in line and b in line:        # 同一路段內：照路段走（環狀或並行線時最短路可能不同）
                i, j = min(((i, j) for i in line[a] for j in line[b]), key=lambda x: abs(x[0] - x[1]))
                out.append((system, seg['id'], i, j))
                continue
            path = None
            if line and out and out[-1][0] == system:   # 換路段：優先在兩個路段的共同站交會
                prev = where[out[-1][:2]]
                if a in prev:
                    def cost(x):
                        return (min(abs(i - j) for i in prev[a] for j in prev[x]) + min(abs(i - j) for i in line[x] for j in line[b]))
                    both = [x for x in prev if x in line]
                    if both and b in line:
                        x = min(both, key=cost)
                        path = []
                        for lid, rows, u, v in ((out[-1][1], prev, a, x), (seg['id'], line, x, b)):
                            i, j = min(((i, j) for i in rows[u] for j in rows[v]), key=lambda q: abs(q[0] - q[1]))
                            if i != j:
                                path.append((system, lid, i, j))
            if path is None:
                path = shortest(graph, a, b)
            if path is None:
                print(f"⚠️  {train['type']}：{a}～{b} 接不起來")
            out += path or []
        last = next((x for x in reversed(stops) if x), None)
    return out


def links_of(used):
    """換公司的同名站：兩邊併成同一站（格式同 setting.json 的 station_links）"""
    names = {f"{s}/{st['id']}": st['name'] for s, line in used for st in segments_of(s)[line]}
    links = {}

    def root(i):
        while i in links:
            i = links[i]
        return i
    for a, b, *kind in load('network.json')['transfers']:
        if kind != ['walk'] and a in names and b in names and names[a] == names[b] and root(a) != root(b):
            links[root(b)] = root(a)
    return {k: root(k) for k in links}


def arrange(steps, links, prefix):
    """走過的區間 → 運行圖的 lines。
    端點相同的接成一條；其餘的支線放在分岔站靠近的那一側，並讓分岔站朝向主線"""
    spans = {}
    for s, line, i, j in steps:
        spans.setdefault((s, line), []).append([min(i, j), max(i, j)])
    left = []                       # [系統, 路段, from, to]
    for (s, line), parts in spans.items():
        merged = []
        for lo, hi in sorted(parts):
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        left += [(s, line, lo, hi) for lo, hi in merged]

    def at(sl, i):
        st = segments_of(sl[0])[sl[1]][i]
        return links.get(f"{sl[0]}/{st['id']}", f"{sl[0]}/{st['id']}")

    def km(sl):
        st = segments_of(sl[0])[sl[1]]
        return abs(st[sl[3]]['km'] - st[sl[2]]['km'])

    def flip(sl):
        return sl[0], sl[1], sl[3], sl[2]

    def length(chain):
        return sum(map(km, chain))

    def busy(sl):                   # 走過這段的區間數：分岔時優先接車多的那邊
        return sum(1 for s, line, i, j in steps if (s, line) == sl[:2] and min(i, j) < max(sl[2:]) and max(i, j) > min(sl[2:])) \
            / (abs(sl[3] - sl[2]) or 1)

    def names(chain):
        out = []
        for sl in chain:
            step = 1 if sl[3] > sl[2] else -1
            out += [segments_of(sl[0])[sl[1]][i]['name'] for i in range(sl[2], sl[3] + step, step)]
        return out

    def turned(chain):
        return [flip(sl) for sl in reversed(chain)]

    left.sort(key=km, reverse=True)
    chains = []
    while left:
        chain = [left.pop(0)]
        for _ in range(2):          # 往尾端接到底，掉頭再接另一端
            while True:
                end = at(chain[-1], chain[-1][3])
                nxt = max((sl for sl in left if end in (at(sl, sl[2]), at(sl, sl[3]))), key=busy, default=None)
                if not nxt:
                    break
                left.remove(nxt)
                chain.append(nxt if at(nxt, nxt[2]) == end else flip(nxt))
            chain = turned(chain)
        # 上下方向照拓樸的順序（以里程多的為準）
        if sum(km(sl) * (1 if sl[3] > sl[2] else -1) for sl in chain) < 0:
            chain = turned(chain)
        chains.append(chain)

    chains.sort(key=length, reverse=True)
    placed = [chains.pop(0)]
    while chains:
        hit = next(((c, p) for c in chains for p in placed if set(names(c)) & set(names(p))), None)
        if not hit:
            placed.append(chains.pop(0))
            continue
        chain, host = hit
        chains.remove(chain)
        a, b = names(host), names(chain)
        shared = [x for x in a if x in b]
        above = sum(a.index(x) for x in shared) / len(shared) < (len(a) - 1) / 2
        if len(set(shared)) > 1:    # 並行的路線：方向與主線一致
            wrong = b.index(shared[0]) > b.index(shared[-1])
        else:
            wrong = (b.index(shared[0]) < (len(b) - 1) / 2) == above
        placed.insert(placed.index(host) + (0 if above else 1), turned(chain) if wrong else chain)

    gap = round(max(sum(map(length, placed)) * 0.04, 0.5), 1)      # 接不起來的地方留空白，兩個站名才都印得出來
    return [{'id': f'{s}/{line}' if prefix else line, 'from': i, 'to': j, **({'gap': gap} if n and not k else {})}
            for n, chain in enumerate(placed) for k, (s, line, i, j) in enumerate(chain)]


def follow(trains, links, systems):
    """順著車走的 lines：[(車次, 區間)] 依出發時刻，照行駛順序一段接一段，折返時同一段路再排一次。
    前後兩筆不在同一站（中間是沒有時刻的回送）時，補上最短的路（idle），縱軸才不會跳到不相鄰的站"""
    graph, _, all_links = network_of(systems)
    suffix = f'|{systems[0]}' if len(systems) > 1 else ''      # 跨公司時前端在車次後面加的系統名

    def sid(s, line, i, table):
        x = f"{s}/{segments_of(s)[line][i]['id']}"
        return table.get(x, x)

    def add(step, no):
        s, line, i, j = step
        last = out[-1] if out else None
        if last and last[:2] == [s, line] and last[4] == no and last[3] == i and (last[3] > last[2]) == (j > i):
            last[3] = j
        else:
            out.append([s, line, i, j, no])

    out, stops = [], {}             # out：[系統, 路段, from, to, 車次（idle 是 None）]
    for t, steps in sorted(trains, key=lambda x: x[0]['segments'][0]['t'][0]):
        stops[t['no']] = {links.get(f'{systems[0]}/{x}', f'{systems[0]}/{x}') for seg in t['segments'] for x, v in zip(seg['s'], seg['v']) if v != 2}
        if out:
            a, b = sid(*out[-1][:2], out[-1][3], all_links), sid(*steps[0][:3], all_links)
            path = shortest(graph, a, b) if a != b else []
            if path is None:
                print(f"⚠️  {t['type']}：{a}～{b} 接不起來")
            for step in path or []:
                add(step, None)
        for step in steps:
            add(step, t['no'])

    lines = []
    for s, line, i, j, no in out:
        item = {'id': f'{s}/{line}' if suffix else line, 'from': i, 'to': j}
        if no is None:
            item['idle'] = True
        else:
            here = [sid(s, line, k, links) for k in range(min(i, j), max(i, j) + 1)]
            item.update(train=no + suffix, stops=[x if suffix else x.split('/', 1)[1] for x in here if x in stops[no]])
        lines.append(item)
    return lines


def routes_of(systems, found, dates, tour_only):
    """路線放全部行駛日走過的區間；整團行程每天走不同的路，改成一天一份（by_day：日期 → routes 的第幾個）"""
    kind_of = kind_of_day(systems[0])
    steps = [(kind, t, steps_of(systems[0], systems, t)) for kind, t in found]
    used = sorted({x[:2] for _, _, st in steps for x in st}, key=lambda x: (systems.index(x[0]), x[1]))
    prefix = len(systems) > 1
    links = links_of(used) if prefix else {}
    out = {}
    if prefix:
        out['compose'] = [{'path': f'data/Japan/{s}/', 'segments': [line for x, line in used if x == s]}
                          for s in systems if any(x == s for x, _ in used)]
        out['station_links'] = links
    if not tour_only:
        out['lines'] = arrange([x for _, _, st in steps for x in st], links, prefix)
        return out
    routes, by_day = [], {}
    for d in dates:
        today = [(t, st) for kind, t, st in steps if kind == kind_of(d) and d in t['dates']]
        lines = arrange([x for _, st in today for x in st], links, prefix)
        if any('gap' in x for x in lines):
            lines = follow(today, links, systems)
        if lines not in routes:
            routes.append(lines)
        by_day[d] = routes.index(lines)
    return {**out, 'routes': routes, 'by_day': by_day}


IMAGE_SIZE = (640, 360)
NOTE = 0x010E                       # EXIF 的 ImageDescription


def images_of(crops):
    """列車名稱 → 卡片圖片的網址。換了原圖或裁切位置就重做縮圖；只有縮圖（剛 clone 下來）就直接用。
    crops：列車名稱 → image_crop（沒寫是 None）"""
    def plain(name):                # 檔名的全形半形、大小寫、空白不同也算同一種車
        return ''.join(unicodedata.normalize('NFKC', name).lower().split())
    done = os.path.join(JAPAN, 'tourist_images')
    raw = os.path.join(JAPAN, 'raw', 'tourist')
    known = {plain(n): n for n in crops}
    os.makedirs(done, exist_ok=True)
    used = {}
    for f in sorted(os.listdir(raw)) if os.path.isdir(raw) else []:
        stem, ext = os.path.splitext(f)
        if ext.lower() not in ('.jpg', '.jpeg', '.png', '.webp'):
            print(f'⚠️  {f}：不支援這種圖檔，請改用 jpg、png 或 webp')
            continue
        name = known.get(plain(stem))
        if not name:
            print(f'⚠️  {f}：清單裡沒有這個列車名稱')
            continue
        if name in used:            # 副檔名不同的兩張
            print(f'⚠️  {name} 有兩張原圖，用 {used[name]}，略過 {f}')
            continue
        used[name] = f
        src = os.path.join(raw, f)
        dst, stamp = os.path.join(done, name + '.webp'), os.stat(src).st_mtime_ns
        # 縮圖的修改時間設成與原圖相同，不同就是換過圖（複製進來的舊照片時間可能比縮圖早，不能只比新舊）
        from PIL import Image, ImageOps     # 有原圖時才需要 Pillow
        x, y, zoom = crops[name] or (0.5, 0.5, 1)
        crop = f'crop {x} {y} {zoom}'       # 記在縮圖的說明欄，改了裁切位置才知道要重做
        if os.path.exists(dst) and os.stat(dst).st_mtime_ns // 10**9 == stamp // 10**9:
            with Image.open(dst) as im:
                if im.getexif().get(NOTE) == crop:
                    continue
        with Image.open(src) as im:         # 照 EXIF 轉正；原圖的 EXIF 不帶過去（可能有拍攝地點）
            im = ImageOps.exif_transpose(im).convert('RGB')
        w = min(im.width, im.height * IMAGE_SIZE[0] / IMAGE_SIZE[1]) / max(zoom, 1)
        h = w * IMAGE_SIZE[1] / IMAGE_SIZE[0]
        left, top = min(max(x * im.width - w / 2, 0), im.width - w), min(max(y * im.height - h / 2, 0), im.height - h)
        note = Image.Exif()
        note[NOTE] = crop
        im.resize(IMAGE_SIZE, Image.LANCZOS, box=(left, top, left + w, top + h)).save(dst, quality=78, method=6, exif=note)
        os.utime(dst, ns=(stamp, stamp))
        print(f'🖼️  {name}（{os.path.getsize(dst) / 1024:.0f} KB）')
    out = {}
    for name in crops:
        path = os.path.join(done, name + '.webp')
        if os.path.exists(path):
            with open(path, 'rb') as f:     # 版本號：換圖後瀏覽器才不會用舊的
                out[name] = f'data/Japan/tourist_images/{name}.webp?v={hashlib.md5(f.read()).hexdigest()[:8]}'
    return out


def main():
    groups, count = [], 0
    images = images_of({e['name']: e.get('image_crop') for g in load('tourist_spec.json')['groups'] for e in g['trains']})
    for g in load('tourist_spec.json')['groups']:
        out = []
        for e in g['trains']:
            systems = e['systems']
            found = trains_of(systems[0], e['types'])
            missing = [t for t in e['types'] if t not in {t['type'] for _, t in found}]
            if missing:
                print(f"⚠️  {e['name']}：班表裡沒有 {missing}")
            if not found:
                continue
            days, tour_only = days_of(systems[0], found), all(t.get('tour_only') for _, t in found)
            out.append({'name': e['name'], 'route': e['route'], 'types': e['types'], 'path': f'data/Japan/{systems[0]}/',
                        'color': color_of(systems[0], e['types']),
                        **({'image': images[e['name']]} if e['name'] in images else {}),
                        'calendar': load(systems[0], 'json', 'setting.json').get('holiday_calendar'),
                        **({'tour_only': True} if tour_only else {}), 'days': days,
                        **routes_of(systems, found, days.get('dates'), tour_only)})
        groups.append({'name': g['name'], 'trains': out})
        count += len(out)
    path = os.path.join(JAPAN, 'tourist.json')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'groups': groups}, f, ensure_ascii=False, separators=(',', ':'))
    print(f'✅ {count} 種觀光列車 → data/Japan/tourist.json（{os.path.getsize(path) / 1024:.0f} KB）')


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
