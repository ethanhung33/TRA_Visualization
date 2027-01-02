#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
convert_timetable.py — 把 raw_timetable.json 轉成前端讀取的格式

輸入：raw/raw_timetable.json（timetable.py 的產出）
輸出：json/timetable/timetable_weekday.json、timetable_holiday.json

核心是「派段」：把一班車的停靠序列切成 topology 的 segment。做法是走訪相鄰停靠對，
取兩站共同所屬的 segment，並貪婪地讓同一 segment 延伸到不能再延伸為止 —— 這樣
跨線直通車（如 湘南新宿ライン 走 東海道→山手貨物→東北）會自然被切成數個 segment，
且不會像「對每個 segment 取站名交集」那樣在並行複線上把同一班車重複輸出。

用法：
    py data/Japan/JR_East/script/convert_timetable.py
"""
import sys
import re
import json
import unicodedata
from pathlib import Path
from collections import defaultdict, Counter
from datetime import date

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

sys.path.insert(0, str(Path(__file__).parent))
from station_name import clean_station_name   # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
from interpolate_passes import PassInterpolator   # noqa: E402
from opday import OpCalendar   # noqa: E402
from neighbour import Neighbour   # noqa: E402
import tourist_trains   # noqa: E402
from build_setting import P, SYSTEM_ONLY_PRESETS, SYSTEM_LABEL, span_km   # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
JSON_DIR = Path(__file__).parent.parent / "json"
RAW_DIR = JSON_DIR.parent / "raw"
METRO_BORDERS = {"中野", "西船橋"}
UEHARA = "代々木上原"
OUT_DIR = JSON_DIR / "timetable"

# 新幹線已有獨立系統（東北・北海道・上越・北陸 / 東海道・山陽・九州），此處排除。
SKIP_TYPES = {"新幹線"}

# ==========================================================================
# 直通進入的他社路網。這些站不在本系統拓樸內，但不該直接丟掉：包成
# is_other segment，前端不畫在運行圖上，而是在底部資訊面板以該 operator 名列出。
# 依站名判斷 operator；未收錄者歸為「他社線」。
# ==========================================================================
OTHER_OPERATORS = {
    "相模鉄道": {
        "羽沢横浜国大", "西谷", "二俣川", "鶴ケ峰", "希望ケ丘", "三ツ境", "瀬谷",
        "相模大塚", "さがみ野", "かしわ台", "海老名", "星川", "天王町", "和田町",
        "上星川", "いずみ野", "いずみ中央", "ゆめが丘", "湘南台", "南万騎が原",
        "緑園都市", "弥生台", "西横浜", "平沼橋",
    },
    "東京臨海高速鉄道": {
        "品川シーサイド", "天王洲アイル", "東京テレポート", "国際展示場",
        "東雲", "新木場",
    },
    "仙台空港鉄道": {"杜せきのした", "美田園", "仙台空港"},
    # 常磐緩行線→千代田線、中央・総武緩行線→東西線 的直通
    "東京メトロ": {
        "北千住", "町屋", "千駄木", "根津", "湯島", "新御茶ノ水", "大手町",
        "二重橋前", "日比谷", "霞ケ関", "国会議事堂前", "赤坂", "乃木坂",
        "表参道", "明治神宮前", "代々木公園", "代々木上原",
        "落合", "高田馬場", "早稲田", "神楽坂", "九段下", "竹橋", "日本橋",
        "茅場町", "門前仲町", "木場", "東陽町", "南砂町", "葛西", "浦安",
        "南行徳", "行徳", "妙典", "原木中山",
    },
    "小田急電鉄": {
        "東北沢", "下北沢", "世田谷代田", "梅ヶ丘", "豪徳寺", "経堂",
        "千歳船橋", "祖師ヶ谷大蔵", "成城学園前", "喜多見", "和泉多摩川",
        "登戸", "向ヶ丘遊園", "生田", "読売ランド前", "百合ケ丘", "新百合ケ丘",
        "柿生", "鶴川", "玉川学園前", "町田", "相模大野", "小田急相模原",
        "本厚木", "伊勢原", "秦野", "新松田", "小田原",
    },
    "えちごトキめき鉄道": {
        "春日山", "高田", "南高田", "上越妙高", "北新井", "新井", "二本木",
        "関山", "妙高高原", "谷浜", "有間川", "名立", "筒石", "能生", "浦本",
    },
    "伊豆急行": {
        "南伊東", "川奈", "富戸", "城ケ崎海岸", "城ヶ崎海岸", "伊豆高原",
        "伊豆大川", "伊豆北川", "伊豆熱川", "片瀬白田", "今井浜海岸", "河津",
        "稲梓", "蓮台寺", "伊豆急下田",
    },
    "東武鉄道": {
        "下今市", "東武日光", "鬼怒川温泉", "新藤原", "新鹿沼", "板荷", "明神",
        "下小代", "大桑", "今市", "上今市", "栃木", "新大平下", "静和", "藤岡",
    },
    "IGRいわて銀河鉄道": {"厨川", "巣子", "滝沢", "渋民", "好摩", "岩手川口", "沼宮内"},
    "青い森鉄道": {"目時", "三戸", "諏訪ノ平", "剣吉", "苫米地", "北高岩", "八戸",
                  "陸奥市川", "小繋", "乙供", "上北町", "野辺地", "浅虫温泉"},
    "しなの鉄道": {"上田", "戸倉", "屋代", "坂城", "西上田", "信濃国分寺"},
    "北越急行": {"うらがわら", "大池いこいの森", "くびき", "犀潟"},
    "会津鉄道": {"西若松", "芦ノ牧温泉", "湯野上温泉", "会津田島"},
    "JR東海": {"三島", "沼津", "静岡", "浜松", "名古屋", "御殿場", "甲府", "富士"},
    "JR西日本": {"岡山", "京都", "新大阪", "大阪", "神戸", "新神戸", "高松", "出雲市",
                "米子", "松江", "糸魚川", "直江津"},
}
OTHER_OPERATORS["北越急行"] |= {"魚沼丘陵", "美佐島", "しんざ", "十日町", "まつだい", "ほくほく大島", "虫川大杉"}
OTHER_OPERATORS["しなの鉄道"] |= {"北長野", "三才", "平原", "御代田", "信濃追分", "中軽井沢", "軽井沢"}
OTHER_OPERATORS["阿武隈急行"] = {"岡", "東船岡", "南角田", "角田", "北丸森", "丸森", "あぶくま", "兜", "富野",
                             "やながわ希望の森公園前"}
OTHER_OPERATORS["JR東日本 利府支線"] = {"新利府", "利府"}      # 自家的支線，拓樸沒有收錄
OTHER_OPERATORS["JR東日本 BRT"] = {        # 気仙沼線・大船渡線 改以巴士行駛後增設的站
    "大谷まち", "岩月", "赤岩港", "気仙沼市立病院", "東新城", "南三陸町役場・病院前", "志津川中央団地", "西下", "碁石海岸口",
    "大船渡丸森", "大船渡魚市場前", "地ノ森", "田茂山", "栃ヶ沢公園", "高田高校前", "高田病院", "内湾入口", "奇跡の一本松",
    "長部", "唐桑大沢", "八幡大橋"}
STATION_TO_OPERATOR = {st: op for op, sts in OTHER_OPERATORS.items() for st in sts}
# 已收錄的公司：面板可點過去；站名沒列在上面的，查該系統的拓樸
OTHER_PATHS = {"東京メトロ": "data/Japan/Tokyo_Metro/", "JR東海": "data/Japan/JR_Central/", "JR西日本": "data/Japan/JR_West/",
               "小田急電鉄": "data/Japan/Odakyu/", "東武鉄道": "data/Japan/Tobu/",
               "えちごトキめき鉄道": "data/Japan/Echigo_Tokimeki/", "しなの鉄道": "data/Japan/Shinano_Railway/",
               "青い森鉄道": "data/Japan/Aoimori/", "IGRいわて銀河鉄道": "data/Japan/IGR_Iwate/",
               "伊豆急行": "data/Japan/Izukyu/", "北越急行": "data/Japan/Hokuetsu/",
               "富士急行": "data/Japan/Fujikyu/"}
for _op in ("えちごトキめき鉄道", "しなの鉄道", "青い森鉄道", "IGRいわて銀河鉄道", "JR東海", "JR西日本", "小田急電鉄", "東武鉄道", "富士急行"):
    _topo = json.loads((ROOT / OTHER_PATHS[_op] / "json/topology.json").read_text(encoding="utf-8"))
    for _g in _topo["segments"]:
        for _s in _g["stations"]:
            STATION_TO_OPERATOR.setdefault(_s["name"], _op)

# ==========================================================================
# 同名跨運營商的站 (AMBIGUOUS)：站名同時存在於本系統與他社。
# 例：りんかい線也有「大井町」，與 JR 京浜東北線的大井町不同站。埼京線直通
# りんかい線的車若把它當成 JR 大井町，就會與 大崎 形成假的派段斷點。
# 判準：該停靠的前後若出現該他社的專屬站，就視為他社的同名站。
#   {站名: (operator, 該 operator 的指標站集合)}
# ==========================================================================
AMBIGUOUS = {
    "大井町": ("東京臨海高速鉄道",
              {"品川シーサイド", "天王洲アイル", "東京テレポート",
               "国際展示場", "東雲", "新木場"}),
    # IGR 青山（盛岡旁）≠ 越後線 青山（新潟）。花輪線直通 IGR 的車曾把 盛岡↔青山
    # 誤認為本系統相鄰停靠，前端因而沿拓樸繞路 盛岡→…→新潟。
    "青山": ("IGRいわて銀河鉄道", {"厨川", "巣子", "滝沢", "渋民"}),
    # 相鉄 大和 ≠ 水戸線 大和；東葉高速 村上 ≠ 羽越本線 村上
    "大和": ("相模鉄道", {"瀬谷", "相模大塚", "さがみ野", "三ツ境", "鶴間"}),
    "村上": ("東葉高速鉄道", {"東葉勝田台", "八千代中央", "八千代緑が丘"}),
}
# 常磐線直通小田急的車：登戸、町田、海老名、厚木 是小田急的站，不是南武線、横浜線、相模線的
_odakyu = {s["name"] for g in json.loads((ROOT / OTHER_PATHS["小田急電鉄"] / "json/topology.json").read_text(encoding="utf-8"))["segments"]
           for s in g["stations"]}
_shared = {"登戸", "町田", "海老名", "厚木"}
AMBIGUOUS.update({n: ("小田急電鉄", _odakyu - _shared - {"新宿", "藤沢", "小田原", "大和"}) for n in _shared})
# 直通東武日光線的特急停的是東武的 栃木，不是両毛線的
AMBIGUOUS["栃木"] = ("東武鉄道", {"新鹿沼"})
# 富士急行 十日市場 ≠ 横浜線 十日市場
AMBIGUOUS["十日市場"] = ("富士急行", {"都留文科大学前", "東桂"})
OTSUKI = "大月"
FUJIKYU = {s["name"] for g in json.loads((ROOT / OTHER_PATHS["富士急行"] / "json/topology.json").read_text(encoding="utf-8"))["segments"]
           for s in g["stations"]}
# 大宮 起到 栗橋 的里程 ÷ 大宮→栗橋（JR）→栃木（東武）
KURIHASHI, KURIHASHI_SHARE = "栗橋", 26.9 / (26.9 + 31.0)


def via_kurihashi(stops):
    """直通東武日光線的特急在 栗橋 換到東武的線路，只換乘務員、不載客，官網沒列 → 補一個通過點當邊界站，時刻依里程推算"""
    for i in range(1, len(stops)):
        a, b = stops[i - 1], stops[i]
        if {a["sta"], b["sta"]} == {"大宮", "栃木"} and (a.get("_other_op") or b.get("_other_op")) == "東武鉄道":
            share = KURIHASHI_SHARE if a["sta"] == "大宮" else 1 - KURIHASHI_SHARE
            t = round(a["dep"] + (b["arr"] - a["dep"]) * share)
            stops.insert(i, {"sta": KURIHASHI, "arr": t, "dep": t, "_pass": True})
            return


# 越後湯沢 起的里程：六日町（北越急行的起點）、魚沼丘陵、十日町
MUIKAMACHI, TOKAMACHI_KM = [("六日町", 17.6), ("魚沼丘陵", 21.2)], 33.5


def via_muikamachi(stops):
    """直通北越急行的特急（ほくほく十日町雪まつり）越後湯沢→十日町 不停車，官網沒列交界站 → 補通過點，時刻依里程推算。
    多補一個 魚沼丘陵，十日町 才不會被當成飯山線的站。"""
    for i in range(1, len(stops)):
        a, b = stops[i - 1], stops[i]
        if {a["sta"], b["sta"]} == {"越後湯沢", "十日町"}:
            down = a["sta"] == "越後湯沢"
            add = []
            for name, km in MUIKAMACHI if down else MUIKAMACHI[::-1]:
                t = round(a["dep"] + (b["arr"] - a["dep"]) * (km if down else TOKAMACHI_KM - km) / TOKAMACHI_KM)
                add.append({"sta": name, "arr": t, "dep": t, "_pass": True})
            stops[i:i] = add
            return


def resolve_ambiguous(stops):
    """把同名他社站標記為 _other，使其不被當成本系統拓樸站。"""
    names = [s["sta"] for s in stops]
    for i, s in enumerate(stops):
        info = AMBIGUOUS.get(s["sta"])
        if not info:
            continue
        op, markers = info
        neigh = set(names[max(0, i - 2):i + 3])
        if neigh & markers:
            s["_other_op"] = op



# ------------------------------------------------------------------ 運転日・去重
def zen2han(s):
    return unicodedata.normalize("NFKC", s)


def data_month(raw):
    """詳情頁網址的年月（/2701/ → 2027-01-01）：運転日沒寫年份，以此推算。"""
    yymm = Counter(t["url"].split("/")[3] for t in raw).most_common(1)[0][0]
    return date(2000 + int(yymm[:2]), int(yymm[2:]), 1)


def merge_variants(raw, cal):
    """去重並算出每班的行駛日 _run → (列車清單, {id(原始列車): 代表列車}, 看不懂的運転日)。

    同番号・同起訖的列車：時刻完全相同 → 合併行駛日；時刻不同（工程日改點等）→ 各自保留，
    行駛日重疊時歸停靠站較多的一筆，同一天不會畫兩次。
    """
    groups, unknown = defaultdict(list), Counter()
    for t in raw:
        run = cal.running(t["opday"])
        if run is None:
            unknown[t["opday"]] += 1
            run = set(cal.all)
        t["_run"] = run
        st = t["stops"]
        groups[(t["no"], st[0]["sta"], st[0]["dep"], st[-1]["sta"], t["type"])].append(t)
    out, rep = [], {}
    for members in groups.values():
        kept = {}
        for t in sorted(members, key=lambda t: -len(t["stops"])):
            k = tuple((s["sta"], s["arr"], s["dep"]) for s in t["stops"])
            if k in kept:
                kept[k]["_run"] |= t["_run"]
            else:
                kept[k] = t
            rep[id(t)] = kept[k]
        taken, alive = set(), []
        for t in kept.values():
            t["_run"] -= taken
            taken |= t["_run"]
            if t["_run"]:
                alive.append(t)
        for t in members:
            if alive and not rep[id(t)]["_run"]:
                rep[id(t)] = alive[0]
        out.extend(alive)
    return out, rep, unknown


def join_extensions(uniq, rep, by_page):
    """北越急行直通車的延長運轉：官網把延長段列成另一個番号（840M 在假日從 越後湯沢 開，多出 8840M 越後湯沢→六日町），
    駅探的北越急行班表則是一整班 840M，兩家合併時延長段會畫兩次 → 有延長的日子接成一班，沒延長的日子照舊。
    延長段列在同一頁的前一欄或後一欄，番号是 8 開頭的四位數（841M 前後各有 8839M、8841M）。回傳 (列車清單, 接了幾組)。"""
    def extends(x, base):
        return re.fullmatch(r"8\d{3}M", x["no"]) and re.fullmatch(r"8\d\dM", base["no"])

    bases = {}                                    # id(原列車) → [原列車, {id(延長段): 延長段}]
    for cols in by_page.values():
        for c in sorted(cols):
            for a, b in ((cols[c], cols.get(c + 1)), (cols.get(c + 1), cols[c])):
                if a and b and extends(b, a) and any(STATION_TO_OPERATOR.get(s["sta"]) == "北越急行" for s in a["stops"]):
                    a, b = rep[id(a)], rep[id(b)]
                    bases.setdefault(id(a), [a, {}])[1][id(b)] = b
    out = list(uniq)
    for base, exts in bases.values():
        run = set.intersection(base["_run"], *(x["_run"] for x in exts.values()))
        if not run:
            continue
        stops = [dict(s) for s in base["stops"]]
        for x in exts.values():
            more = [dict(s) for s in x["stops"]]
            if more[-1]["sta"] == stops[0]["sta"]:
                stops = more[:-1] + [{**stops[0], "arr": more[-1]["arr"]}] + stops[1:]
            elif more[0]["sta"] == stops[-1]["sta"]:
                stops = stops[:-1] + [{**stops[-1], "dep": more[0]["dep"]}] + more[1:]
            else:
                raise ValueError(f"延長段接不上：{base['no']} {x['no']}")
            x["_run"] = x["_run"] - run
        base["_run"] = base["_run"] - run
        out.append({**base, "stops": stops, "_run": run})
    return [t for t in out if t["_run"]], len(bases)


def join_fujikyu(uniq, rep, by_page):
    """中央線直通富士急行的普通車在 大月 換番号（1825M→2825M、2726M→726M），富士急區間在官網是另一欄，
    整班都在他社線上，原本會被丟掉 → 接到 JR 那班車上，番号用 JR 的。回傳 (列車清單, 接了幾組)。"""
    def outside(t):
        return all(s["sta"] in FUJIKYU for s in t["stops"])

    pairs = {}                                    # (id(JR 列車), id(富士急區間)) → (JR 列車, 富士急區間)
    for cols in by_page.values():
        for c in sorted(cols):
            a, b = cols[c], cols.get(c + 1)
            if b and any(s.get("direct") and s["sta"] == OTSUKI for s in a["stops"]) and outside(a) != outside(b):
                jr, fj = (rep[id(x)] for x in ((b, a) if outside(a) else (a, b)))
                pairs[id(jr), id(fj)] = (jr, fj)
    for jr, fj in pairs.values():
        if jr["_run"] - fj["_run"]:
            raise ValueError(f"富士急區間的行駛日與 JR 不同：{jr['no']} {fj['no']}")
        stops, more = jr["stops"], [dict(s) for s in fj["stops"]]
        if more[0]["sta"] == stops[-1]["sta"] == OTSUKI:
            jr["stops"] = stops[:-1] + [{**stops[-1], "dep": more[0]["dep"], "direct": False}] + more[1:]
        elif more[-1]["sta"] == stops[0]["sta"] == OTSUKI:
            jr["stops"] = more[:-1] + [{**stops[0], "arr": more[-1]["arr"]}] + stops[1:]
        else:
            raise ValueError(f"富士急區間接不上：{jr['no']} {fj['no']}")
    gone = {id(fj) for _, fj in pairs.values()}
    return [t for t in uniq if id(t) not in gone], len(pairs)


# -------------------------------------------------------------------- 派段邏輯
def build_segment_index(topo):
    """station name → set(segment id)；segment id → {name: index}。"""
    name2segs = defaultdict(set)
    seg_order = {}
    for seg in topo["segments"]:
        idx = {}
        for i, st in enumerate(seg["stations"]):
            name2segs[st["name"]].add(seg["id"])
            idx[st["name"]] = i
        seg_order[seg["id"]] = idx
    return name2segs, seg_order


def find_gaps(stops, runs, name2id):
    """找出「相鄰停靠都在拓樸內、卻沒被任何 run 覆蓋」的斷點。

    這種洞很危險：前端會自行沿拓樸補出兩站之間的實體路徑，若兩站只在別處有共同
    路徑，就會把列車**繞錯邊**（實例：湘南新宿ライン 2860Y 因 武蔵小杉↔大崎 缺
    連絡段，被繞成 品川→東京→上野→池袋，真正停靠的 大崎/恵比寿/渋谷/新宿 全被丟掉）。
    回傳 [(前站, 後站), ...]。
    """
    covered = set()
    for _, sub in runs:
        for a, b in zip(sub, sub[1:]):
            covered.add((id(a), id(b)))
    gaps = []
    for a, b in zip(stops, stops[1:]):
        if (id(a), id(b)) in covered:
            continue
        if is_own(a, name2id) and is_own(b, name2id):
            gaps.append((a["sta"], b["sta"]))
    return gaps


def is_own(stop, name2id):
    """這個停靠是否算「本系統拓樸內的站」（他社同名站不算）。"""
    return stop["sta"] in name2id and not stop.get("_other_op")


def assign_segments(stops, name2segs, seg_order):
    """把停靠序列切成 [(segment_id, [stop, ...]), ...]。"""
    # 標記為他社同名站者不參與派段（見 AMBIGUOUS）
    cand = [set() if s.get("_other_op") else name2segs.get(s["sta"], set())
            for s in stops]
    runs = []
    i = 0
    n = len(stops)
    while i < n - 1:
        common = cand[i] & cand[i + 1]
        if not common:
            i += 1
            continue

        # 選能一路延伸最遠的 segment；平手時取兩站索引距離最小者（避免繞遠線）
        def reach(seg):
            j = i + 1
            while j + 1 < n and seg in cand[j + 1]:
                j += 1
            return j

        # 排序鍵：能延伸最遠 → 兩站索引距離最小（避免繞遠線）→ segment id。
        # 最後一項是為了**決定性**：common 是 set，迭代順序受字串 hash 隨機化影響，
        # 少了它會讓平手時的選擇每次執行都不同（曾造成 segment 有無列車忽上忽下）。
        best = max(sorted(common),
                   key=lambda s: (reach(s),
                                  -abs(seg_order[s][stops[i]["sta"]]
                                       - seg_order[s][stops[i + 1]["sta"]])))
        j = reach(best)
        runs.append((best, stops[i:j + 1]))
        i = j
    return runs


def other_segments(stops, name2id):
    """把「連續落在拓樸外」的停靠包成 is_other segment。

    依 skill 規範：段內真正的他社站用**站名字串**，但頭尾的境界站（同時屬於本系統
    拓樸的交接站，如 羽沢横浜国大 相鄰的 武蔵小杉）必須用**本系統的拓樸 id**，
    否則前端資訊面板會把境界站誤畫進他社框、與相鄰本系統段重複列出。
    """
    out = []
    n = len(stops)
    i = 0
    while i < n:
        if is_own(stops[i], name2id):
            i += 1
            continue
        j = i
        while j + 1 < n and not is_own(stops[j + 1], name2id):
            j += 1
        lo = i - 1 if i > 0 else i          # 含前境界站
        hi = j + 1 if j + 1 < n else j      # 含後境界站
        block = stops[lo:hi + 1]
        ops = Counter(s.get("_other_op") or STATION_TO_OPERATOR.get(s["sta"], "")
                      for s in block if not is_own(s, name2id))
        ops.pop("", None)
        op_name = ops.most_common(1)[0][0] if ops else "他社線"

        s_list, t_list, v_list = [], [], []
        for k, x in enumerate(block):
            # 境界站用本系統拓樸 id；真正的他社站（含同名站）用站名字串
            s_list.append((x.get("_sid") or name2id[x["sta"]])
                          if is_own(x, name2id) else x["sta"])
            t_list.extend([x["arr"], x["dep"]])
            v_list.append(2 if x.get("_pass") else 0 if k == 0 else (3 if k == len(block) - 1 else 1))
        out.append({"id": f"other_{op_name}", "s": s_list, "t": t_list,
                    "v": v_list, "is_other": True, "system_name": op_name,
                    **({"system_path": OTHER_PATHS[op_name]} if op_name in OTHER_PATHS else {})})
        i = j + 1
    return out


def uniquify_train_no(out):
    """JR 東日本的列車番号只在各支社內唯一，全系統撞號（441M 就有 福島→米沢、大月→長野、
    長岡→新潟…共 7 班）。前端以 `no` 為主鍵（選取、直通配對、搜尋），撞號會讓點 A 車、
    面板卻顯示 B 車。依引擎既有慣例（JR_West 同法）改成 `號碼|首站id`，`|` 之後只作
    唯一鍵、前端不顯示。仍撞者再加首站發車時刻、序號。coupled_with 的 train_id 一併回填。
    """
    groups = defaultdict(list)
    for item in out:
        groups[item["no"]].append(item)
    new_no = {}
    for no, items in groups.items():
        if len(items) == 1:
            new_no[items[0]["_rid"]] = no
            continue
        keys = {}
        for item in items:
            own = [sg for sg in item["segments"] if not sg.get("is_other")] or item["segments"]
            first = min(own, key=lambda sg: sg["t"][0] if sg["t"][0] is not None else 1e9)
            keys[item["_rid"]] = f"{no}|{first['s'][0]}"
        cnt = Counter(keys.values())
        for item in items:
            k = keys[item["_rid"]]
            if cnt[k] > 1:
                own = [sg for sg in item["segments"] if not sg.get("is_other")] or item["segments"]
                k = f"{k}_{int(min(sg['t'][0] for sg in own if sg['t'][0] is not None))}"
            keys[item["_rid"]] = k
        seen = Counter()
        for item in items:
            k = keys[item["_rid"]]
            seen[k] += 1
            new_no[item["_rid"]] = k if seen[k] == 1 else f"{k}_{seen[k]}"
    dropped = 0
    for item in out:
        item["no"] = new_no[item["_rid"]]
        if "coupled_with" not in item:
            continue
        kept = []
        for c in item["coupled_with"]:
            rid = c.pop("_partner")
            if rid in new_no:
                c["train_id"] = new_no[rid]
                kept.append(c)
            else:
                # 對象整班跑在他社線、未輸出：留著舊號碼會誤配到另一班同號的車
                dropped += 1
        if kept:
            item["coupled_with"] = kept
        else:
            del item["coupled_with"]
    for item in out:
        del item["_rid"]
    n = sum(1 for items in groups.values() if len(items) > 1)
    print(f"🔢 撞號 {n} 個列車番号 → 已改為 `號碼|首站id` 唯一鍵；"
          f"移除對象未輸出的配對 {dropped} 筆")


def build_system_sets(topo):
    """SYSTEM_LABEL 各 preset → (系統名, 站 id 集合, 總長 km)。"""
    seg_by_id = {s["id"]: s for s in topo["segments"]}
    out = []
    for key, name, vt, lines, btn in P + SYSTEM_ONLY_PRESETS:
        if key not in SYSTEM_LABEL:
            continue
        ids = set()
        for l in lines:
            sid = l if isinstance(l, str) else l["id"]
            sts = seg_by_id[sid]["stations"]
            names = [x["name"] for x in sts]
            i, j = 0, len(sts) - 1
            if isinstance(l, dict):
                i = names.index(l["start"]) if "start" in l else 0
                j = names.index(l["end"]) if "end" in l else len(sts) - 1
            i, j = min(i, j), max(i, j)
            ids.update(x["id"] for x in sts[i:j + 1])
        out.append((SYSTEM_LABEL[key], ids, span_km(lines, seg_by_id)))
    return out


def needs_system_label(futsu):
    """哪些普通車需要標系統名：只有「同一段路上普通車停站模式不同」處才需要。

    中央本線 大月–長野 的普通全都站站停，標「中央線」沒有資訊量；山手線視圖裡則同時有
    站站停的山手線/京浜東北線、與只停其中幾站的東海道線/宇都宮線普通，才需要區分。
    以「(站, segment)」為單位判定：M = 同一 segment 上有普通停、也有普通通過 (v=2) 的站。
    （不能只看站：秋葉原 在東北本線上被宇都宮線通過，但各駅停車停的是総武線上的秋葉原，
    兩者停站模式互不相干。）符合任一者即需標註：
      1. 停靠了 M 中的站（本身是站站停的那方：山手線停 有楽町）；
      2. 通過了 M 中的站（本身是跳站的那方：東海道線過 有楽町）；
      3. 相鄰兩停靠站的區間，與另一班「中間通過 M 站」的普通相同（高崎線 東京–上野
         走自己的 segment、資料上沒有通過站，但與宇都宮線跳過 神田/秋葉原/御徒町 的區間相同）。
    """
    def own_points(item):
        return [((x, sg["id"]), v) for sg in item["segments"] if not sg.get("is_other")
                for x, v in zip(sg["s"], sg["v"])]

    # 停、通過都要有一定份量才算（各至少 MIN_MIXED 班、且至少為另一方的 MIN_RATIO）：
    # 零星例外（武蔵野線 西浦和 約 480 班停、僅十餘班むさしの号 通過）不該讓整條線都被標註
    MIN_MIXED, MIN_RATIO = 10, 0.1
    stopped, passed = Counter(), Counter()
    for item in futsu:
        for x, v in own_points(item):
            (passed if v == 2 else stopped)[x] += 1
    M = {x for x in stopped
         if min(stopped[x], passed[x]) >= max(MIN_MIXED, MIN_RATIO * max(stopped[x], passed[x]))}

    skip_pairs = set()          # 中間通過 M 站的相鄰停靠對
    for item in futsu:
        pts = own_points(item)
        last, between = None, False
        for x, v in pts:
            if v == 2:
                between |= x in M
                continue
            if last is not None and last[0] != x[0] and between:
                skip_pairs.add(frozenset((last[0], x[0])))
            last, between = x, False

    need = set()
    for item in futsu:
        pts = own_points(item)
        if any(x in M for x, _ in pts):
            need.add(id(item))
            continue
        stops = [x[0] for x, v in pts if v != 2]
        if any(frozenset(p) in skip_pairs for p in zip(stops, stops[1:]) if p[0] != p[1]):
            need.add(id(item))
    return need


def classify_system(item, system_sets):
    """普通車所屬的運行系統名；判定不了回 None（維持「普通」）。

    1. 包含該車**全部**本系統停靠站的 preset 中，取總長最短者（最具體的系統）。
       例：山手線的車同時被 山手線(34.5km) 與 埼京線(大崎–池袋 經由新宿) 包含 → 山手線。
       山手線站站都停，途中有通過站的就不是（横須賀線 東京–品川、埼京線 池袋–新宿 的
       區間車，停靠站也全在山手線上）。
    2. 否則依路線判定跨系統直通：走 東北本線別線 → 埼京線；走 大崎支線/赤羽線 → 湘南新宿ライン。
    3. 否則取覆蓋率（停靠站落在該 preset 的比例）≥ 60% 者中最高的（平手取較短）：
       頭尾稍微超出系統範圍的直通車（横浜線 橋本→桜木町、常磐線 土浦→品川、
       上野東京ライン 前橋→国府津）。
    """
    own = [sg for sg in item["segments"] if not sg.get("is_other")]
    stops = {sid for sg in own for sid, v in zip(sg["s"], sg["v"]) if v != 2}
    if not stops:
        return None
    skips = any(v == 2 for sg in own for v in sg["v"])
    cands = [(km, label) for label, ids, km in system_sets
             if stops <= ids and not (skips and label == LOOP_TYPE)]
    if cands:
        return min(cands)[1]
    used = {sg["id"] for sg in own}
    if "tohoku_branch_saikyo" in used:
        return "埼京線"
    if used & {"osaki_hinkaku_branch", "akabane_line"}:
        return "湘南新宿ライン"
    best = max(((len(stops & ids) / len(stops), -km, label)
                for label, ids, km in system_sets), default=None)
    if best and best[0] >= 0.6:
        return best[2]
    return None


def add_metro(item, metro, id2name, count):
    """中央・総武緩行線⇄東西線：官網的列車頁在 中野、西船橋 分成兩家，Metro 區間取自本專案的 Tokyo_Metro 班表。

    以番号數字＋境界站時刻配對（485Y ↔ B485S）。常磐緩行線⇄千代田線不用補，列車頁本來就有。
    """
    segs = item["segments"]
    if any(g.get("is_other") for g in segs):
        return segs
    first, last = segs[0], segs[-1]
    a, z = id2name[first["s"][0]], id2name[last["s"][-1]]
    head = tail = None
    if z in METRO_BORDERS:
        tail = metro.after(z, last["t"][-2], item["no"])
        count[z, "→", bool(tail)] += 1
    if a in METRO_BORDERS:
        head = metro.before(a, first["t"][1], item["no"])
        count["→", a, bool(head)] += 1
    return ((metro.segments(head, first["s"][0], "before") if head else []) + segs
            + (metro.segments(tail, last["s"][-1], "after") if tail else []))


def add_odakyu(segs, odakyu, count):
    """常磐緩行線→千代田線→小田急：官網把小田急區間列成另一班車（已略過），停站取自本專案的 Odakyu 班表。

    番号不同，以 代々木上原 的到發時刻＋小田急那筆所記的 代々木公園 時刻配對。
    """
    def metro_time(trip, side):
        g = trip["head"][-1] if side == "head" else trip["tail"][0]
        return dict(zip(g["s"], g["t"][1::2] if side == "head" else g["t"][::2])).get("代々木公園")

    first, last = segs[0], segs[-1]
    if last.get("system_name") == "東京メトロ" and last["s"][-1] == UEHARA:
        near = last["t"][-3]
        hit = odakyu.after(UEHARA, last["t"][-2], check=lambda x: x["head"] and abs((metro_time(x, "head") or 0) - near) <= 1)
        count["→ 小田急", bool(hit)] += 1
        segs = segs + (odakyu.segments(hit, UEHARA, "after") if hit else [])
    if first.get("system_name") == "東京メトロ" and first["s"][0] == UEHARA:
        near = first["t"][2]
        hit = odakyu.before(UEHARA, first["t"][1], check=lambda x: x["tail"] and abs((metro_time(x, "tail") or 0) - near) <= 1)
        count["小田急 →", bool(hit)] += 1
        segs = (odakyu.segments(hit, UEHARA, "before") if hit else []) + segs
    return segs


LOOP_TYPE, LOOP_GAP = "山手線", 6


def link_loop(data, osaki):
    """山手線每繞一圈就在大崎換車次，官網列成兩班，也沒有「直通」標記。車其實照樣往前開，
    所以把同方向、同運用番号（車次末兩碼＋G）、相隔幾分鐘的前後車次接起來。入庫的車沒有下一班。
    與 JR_West 的大阪環狀線相同，只在前一班寫 direct：一圈的起訖同站，兩邊都寫會分不出前後。"""
    path = lambda t: [(sid, sg["t"][2 * i], sg["t"][2 * i + 1])
                      for sg in t["segments"] for i, sid in enumerate(sg["s"])]
    unit = lambda t: t["no"].split("|")[0][-3:]
    trains = [(t, path(t)) for t in data if t["type"] == LOOP_TYPE]
    trains = [(t, p) for t, p in trains if len(p) > 2]
    # 大崎兩側的鄰站：一圈的車從一側進、另一側出
    sides = {p[1][0] for _, p in trains if p[0][0] == osaki}
    starts = defaultdict(list)
    for t, p in trains:
        if p[0][0] == osaki:
            starts[unit(t)].append((p[0][2], p[1][0], t))
    n, ends = 0, 0
    for t, p in trains:
        if p[-1][0] != osaki:
            continue
        ends += 1
        nxt = [b for dep, side, b in starts[unit(t)]
               if side in sides and side != p[-2][0] and 0 <= dep - p[-1][1] <= LOOP_GAP]
        if len(nxt) != 1 or any(c["train_id"] == nxt[0]["no"] for c in t.get("coupled_with", [])):
            continue
        t["coupled_with"] = t.get("coupled_with", []) + [
            {"train_id": nxt[0]["no"], "station_id": osaki, "action": "direct"}]
        n += 1
    print(f"🔁 山手線在大崎接續：{n} 班（抵達大崎 {ends} 班，其餘入庫）")


def main():
    topo = json.load(open(JSON_DIR / "topology.json", encoding="utf-8"))
    raw = json.load(open(RAW_DIR / "raw_timetable.json", encoding="utf-8"))
    # 再正規化一次（idempotent）：舊的 raw 檔可能是未套用異體字轉換前爬的，
    # 這樣不必為了「文挾→文挟」之類的修正重爬 19,000 頁。
    for t in raw:
        for s in t["stops"]:
            s["sta"] = clean_station_name(s["sta"])

    # 站名→id：同名異站（build_topology.py::HOMONYMS）在不同 segment 有不同 id，
    # 故派段後一律以「該 segment 內的站名→id」輸出；全域表只作「是否本系統站」判斷
    # 與境界站/配對站的後備（先出現者優先）。
    seg_name2id = {seg["id"]: {st["name"]: st["id"] for st in seg["stations"]}
                   for seg in topo["segments"]}
    name2id = {}
    for seg in topo["segments"]:
        for st in seg["stations"]:
            name2id.setdefault(st["name"], st["id"])
    name2segs, seg_order = build_segment_index(topo)

    print(f"📥 raw {len(raw)} 班次 / topology {len(topo['segments'])} segment "
          f"/ {len(name2id)} 站")

    # ---- 去重：同一班車可能出現在多個詳情頁（直通配對頁共用） ----
    raw = [t for t in raw if t["type"] not in SKIP_TYPES]
    cal = OpCalendar(data_month(raw))
    uniq, rep, unknown = merge_variants(raw, cal)
    print(f"🔁 去重後 {len(uniq)} 班次（排除新幹線 / 重複頁）")
    if unknown:
        print(f"   ⚠️  看不懂的運転日 {len(unknown)} 種，暫視為每天行駛：{dict(unknown)}")

    # ---- 直通配對：同頁相鄰欄位，前車某站標「直通」→ 與下一欄接續 ----
    by_page = defaultdict(dict)
    for t in raw:
        by_page[t["url"]][t["col"]] = t
    uniq, n = join_extensions(uniq, rep, by_page)
    print(f"➕ 北越急行直通車的延長運轉接成一班：{n} 組")
    uniq, n = join_fujikyu(uniq, rep, by_page)
    print(f"➕ 富士急行直通的普通車接成一班：{n} 組")
    couples = defaultdict(list)   # train key → [{train_id, station_id, action}]

    def link(a, b, sta, action):
        a, b = rep[id(a)], rep[id(b)]
        if a is b or any(c["_partner"] == id(b) for c in couples[id(a)]):
            return
        sid = name2id.get(sta, sta)
        # _partner：撞號改名（見 uniquify_train_no）後再回填成最終的 train_id
        couples[id(a)].append({"train_id": b["no"], "station_id": sid,
                               "action": action, "_partner": id(b)})
        couples[id(b)].append({"train_id": a["no"], "station_id": sid,
                               "action": action, "_partner": id(a)})

    n_direct = n_split = 0
    for cols in by_page.values():
        for c in sorted(cols):
            t, nxt = cols[c], cols.get(c + 1)
            if not nxt:
                continue

            # (1) 直通：頁面在某站印「直通」→ 與下一欄的車次無縫接續
            #     （如 相鉄直通 特急3120 → 普通120M）
            ds = next((s for s in t["stops"] if s.get("direct")), None)
            if ds:
                link(t, nxt, ds["sta"], "direct")
                n_direct += 1
                continue

            # (2) 併結分離：同一頁、**同一列車名**的兩欄，是同一實體列車在某站
            #     分割/併結的兩個編成（如 成田エクスプレス 50号 在東京分成
            #     大船行 2050M 與 新宿行 2250M）。頁面沒有「直通」標記，
            #     故以「共同停靠站且時刻相近」推斷交會站。
            #     少了這個連結，分割後的那一段看起來就像「憑空從東京發車」。
            if t.get("name") and t["name"] == nxt.get("name"):
                shared = [(a, b) for a in t["stops"] for b in nxt["stops"]
                          if a["sta"] == b["sta"]]
                if shared:
                    a, b = min(shared, key=lambda p: abs(p[0]["dep"] - p[1]["dep"]))
                    if abs(a["dep"] - b["dep"]) <= 15:
                        link(t, nxt, a["sta"], "split")
                        n_split += 1
            # (3) 富士回遊：與 あずさ、かいじ 併結，在 大月 分離（上行則併入），列車名不同，同頁同向的兩欄就是
            if (nxt.get("name") or "").startswith("富士回遊") and nxt["stops"][0]["sta"] == OTSUKI:
                link(t, nxt, OTSUKI, "split")
                n_split += 1
            elif (nxt.get("name") or "").startswith("富士回遊") and nxt["stops"][-1]["sta"] == OTSUKI:
                link(t, nxt, OTSUKI, "merge")
                n_split += 1
    print(f"🔗 直通配對 {n_direct} 組、併結/分離配對 {n_split} 組")

    # ---- 轉換 ----
    out, stats = [], Counter()
    dropped_stations = Counter()
    gap_pairs = Counter()
    for t in uniq:
        stops = t["stops"]
        resolve_ambiguous(stops)
        via_kurihashi(stops)
        via_muikamachi(stops)
        runs = assign_segments(stops, name2segs, seg_order)
        # 富士回遊 在 大月 以東併結於あずさ、かいじ，官網只列富士急區間 → 留著這一筆，面板才看得到併結的車
        if not runs and not (t.get("name") or "").startswith("富士回遊"):
            stats["no_segment"] += 1
            for s in stops:
                if s["sta"] not in name2id:
                    dropped_stations[s["sta"]] += 1
            continue

        segments = []
        for seg_id, sub in runs:
            s_list = [seg_name2id[seg_id][x["sta"]] for x in sub]
            for x, sid in zip(sub, s_list):
                x["_sid"] = sid           # 供 other_segments 的境界站沿用同一 id
            t_list = []
            for x in sub:
                t_list.extend([x["arr"], x["dep"]])
            v_list = [2 if x.get("_pass") else 0 if k == 0 else (3 if k == len(sub) - 1 else 1)
                      for k, x in enumerate(sub)]
            segments.append({"id": seg_id, "s": s_list, "t": t_list, "v": v_list})

        # 沒被任何 run 涵蓋的本系統停靠（多在列車首尾：むさしの号 北朝霞→大宮 的 大宮）
        # 以單點段交給 PassInterpolator 找路接上；找不到合理路徑時它會丟掉單點段，
        # 結果與修正前相同。
        covered = {id(x) for _, sub in runs for x in sub}
        for x in stops:
            if id(x) not in covered and is_own(x, name2id):
                sg = sorted(name2segs[x["sta"]])[0]
                segments.append({"id": sg, "s": [seg_name2id[sg][x["sta"]]],
                                 "t": [x["arr"], x["dep"]], "v": [1]})

        for g in find_gaps(stops, runs, name2id):
            gap_pairs[g] += 1

        segments.extend(other_segments(stops, name2id))

        for s in stops:
            if s["sta"] not in name2id:
                dropped_stations[s["sta"]] += 1

        # 種別標籤：具名列車做成「種別＋愛称」（特急ひたち・快速アーバン），與 JR_West
        # 的 train_color 命名一致；号數（ひたち 3号）去掉以免每個号數各自一色。
        label = t["type"] or "普通"
        nm = re.sub(r"\s*\d+\s*号.*$", "", zen2han(t.get("name") or "")).strip()
        if nm and t["type"] in ("特急", "寝台特急", "快速", "急行", "特別快速"):
            label = f"{t['type']}{nm}"

        item = {"no": t["no"], "type": label,
                "segments": segments, "_rid": id(t), "_run": t["_run"]}
        if couples.get(id(t)):
            item["coupled_with"] = couples[id(t)]
        out.append(item)

    # ---- 沿拓樸實際路徑內插通過站 (v=2) ----
    # 不補的話前端只能自己猜兩個停靠之間走哪條路，環狀線與派段斷點都會繞錯邊
    # （NEX 2235M 渋谷→東京 曾被畫成 新宿→池袋→上野 繞一大圈）。見 tools/interpolate_passes.py。
    ip = PassInterpolator(topo)
    for item in out:
        ip.process_train(item)

    # ---- 普通車細分運行系統（東京圈共用車站的 山手線/京浜東北線/東海道線…）----
    system_sets = build_system_sets(topo)
    futsu = [item for item in out if item["type"] == "普通"]
    need = needs_system_label(futsu)
    sys_count = Counter()
    for item in futsu:
        if id(item) not in need:
            continue
        label = classify_system(item, system_sets)
        if label:
            item["type"] = label
            sys_count[label] += 1
    print(f"🚉 普通車細分系統：{dict(sys_count.most_common())}"
          f"（其餘 {sum(1 for i in out if i['type'] == '普通')} 班維持「普通」）")
    print(f"🧭 內插通過站 {ip.stats['pass_added']} 個"
          f"（段內找路 {ip.stats['same_seg']} 種、跨段找路 {ip.stats['cross_seg']} 種）")
    if ip.unreachable:
        print(f"   ⚠️  拓樸上無路可通的相鄰停靠 {len(ip.unreachable)} 種（原樣斷開）")
    if ip.implausible:
        print(f"   ⚠️  隱含速度過高而放棄找路 {len(ip.implausible)} 種（多半實際經他社線，原樣斷開）："
              f"{[f'{a}→{b}' for a, b in ip.implausible]}")

    # ---- 列車番号撞號 → 唯一鍵 ----
    uniquify_train_no(out)

    # ---- 分流輸出 ----
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    runs = [item.pop("_run") for item in out]
    id2name = {st["id"]: st["name"] for seg in topo["segments"] for st in seg["stations"]}
    for day in ("weekday", "holiday"):
        data, metro, odakyu, through = [], Neighbour("Tokyo_Metro", day), Neighbour("Odakyu", day), Counter()
        for item, run in zip(out, runs):
            extra = cal.fields(run, day)
            if extra is None:
                continue
            segs = add_odakyu(add_metro(item, metro, id2name, through), odakyu, through)
            data.append({**item, "segments": segs, **extra})
            stats[f"{day}:" + ("特定日行駛" if "dates" in extra else "特定日停駛" if extra else "每天")] += 1
        link_loop(data, seg_name2id["yamanote_line"]["大崎"])
        with open(OUT_DIR / f"timetable_{day}.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        print(f"📄 timetable_{day}.json: {len(data)} 班次｜東西線、小田急直通（有無配到）{dict(through)}")
    tourist_trains.apply(JSON_DIR.parent)          # 手寫的觀光列車與停駛日（script/tourist_trains.json）

    print(f"\n📊 行駛日分佈：{dict(stats)}")
    topo_ids = {s["id"] for s in topo["segments"]}
    seg_count = Counter(s["id"] for t in out for s in t["segments"])
    used = [i for i in seg_count if i in topo_ids]
    print(f"   有列車的 segment：{len(used)}/{len(topo_ids)}"
          f"（另有 {len(seg_count) - len(used)} 個他社 is_other 段）")
    empty = sorted(topo_ids - set(used))
    if empty:
        print(f"   ⚠️  無列車的 segment {len(empty)}：{empty}")
    if gap_pairs:
        # 斷點已由 PassInterpolator 以全圖最短路補上；列出實際採用的路徑供人工核對，
        # **與實際走法不符**時才需補連絡段（或修拓樸的假邊）。
        print(f"\n🔀 派段斷點 {len(gap_pairs)} 種（無共同 segment，中途斷點已沿拓樸最短路補通過站；位於列車首尾者該站仍被略過）：")
        for (a, b), c in gap_pairs.most_common():
            path = ip.route(name2id[a], name2id[b], None) or []
            via = []
            for _, sg in path:
                if not via or via[-1] != sg:
                    via.append(sg)
            print(f"     {c:6d}  {a} ↔ {b}  經 {' → '.join(via) or '（無路）'}")
    else:
        print("\n✅ 無派段斷點（所有相鄰停靠都落在同一 segment 內）")

    if dropped_stations:
        print(f"\n⚠️  拓樸外站（略過）共 {len(dropped_stations)} 種，前 20：")
        for n, c in dropped_stations.most_common(20):
            print(f"     {c:6d}  {n}")


if __name__ == "__main__":
    main()
