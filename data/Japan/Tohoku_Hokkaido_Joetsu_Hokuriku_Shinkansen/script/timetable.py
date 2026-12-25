from bs4 import BeautifulSoup
import re
import json
import os
import sys
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin
from datetime import date, timedelta
import unicodedata

import odekake

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 4, "tools"))
import polite   # noqa: E402  限速

# ==========================================
# 🌟 全域設定：以今天為準，往前 LOOKBACK / 往後 FORECAST 天
# （可用環境變數 SHINKANSEN_LOOKBACK_DAYS / SHINKANSEN_FORECAST_DAYS 覆寫）
# ==========================================
START_DATE = date.today() - timedelta(days=int(os.environ.get("SHINKANSEN_LOOKBACK_DAYS", "7")))
END_DATE = date.today() + timedelta(days=int(os.environ.get("SHINKANSEN_FORECAST_DAYS", "120")))

script_dir = os.path.dirname(os.path.abspath(__file__))
system_dir = os.path.dirname(script_dir)
json_dir = os.path.join(system_dir, "json")

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

def get_reference_sets():
    weekdays, weekends = set(), set()
    curr = START_DATE
    while curr <= END_DATE:
        d_str = curr.strftime("%Y-%m-%d")
        if curr.weekday() < 5: weekdays.add(d_str)
        else: weekends.add(d_str)
        curr += timedelta(days=1)
    return weekdays, weekends

REF_WEEKDAY, REF_WEEKEND = get_reference_sets()

# ==========================================
# 🔍 核心工具
# ==========================================

def clean_station_name(text):
    text = re.sub(r'\[.*?\]|（.*?）|\(.*?\)|[†*※‡駅]', '', text)
    anomalies = {"東京山区": "東京", "東京都区": "東京", "上野都区": "上野", "仙台仙": "仙台"}
    return anomalies.get(text.strip(), text.strip())

def parse_calendar_logic(soup, current_url):
    current_dates = set()
    variant_urls = set()
    calendar_div = soup.find('div', class_='serviceDayCalendar')
    # 沒有日曆 → 回傳 None，交由「運転日」欄位文字判斷；有日曆但範圍內無運行日 → 空集合
    if not calendar_div: return None, variant_urls

    for table in calendar_div.find_all('table', class_='calendar-month'):
        caption = table.find('caption')
        if not caption: continue
        ym = re.search(r'(\d{4})年(\d{1,2})月', caption.text)
        if not ym: continue
        y, m = int(ym.group(1)), int(ym.group(2))
        
        for td in table.find_all('td'):
            classes = td.get('class', [])
            if 'invalid' in classes: continue
            
            a_tag = td.find('a')
            if a_tag:
                variant_urls.add(urljoin(current_url, a_tag['href']))
            elif 'none' not in classes:
                day_text = td.get_text(strip=True)
                if day_text.isdigit():
                    d = int(day_text)
                    if START_DATE <= date(y, m, d) <= END_DATE:
                        current_dates.add(f"{y}-{m:02d}-{d:02d}")
                        
    return current_dates, list(variant_urls)

def fetch_single_train_detail(url):
    try:
        res = polite.get(url, headers=HEADERS, timeout=15)
        res.encoding = res.apparent_encoding
        soup = BeautifulSoup(res.text, 'html.parser')
        train_div = soup.find('div', class_='trainlist')
        if not train_div: return []
        
        table = train_div.find('table')
        train_names, train_nos, op_dates_text = [], [], {}
        coupling_info_raw = {} # 儲存官方「併結運転」欄位文字
        
        # 🌟 1. 掃描表頭與關鍵資訊欄位
        for tr in table.find_all('tr'):
            th = tr.find('th')
            if not th: continue
            label = th.get_text().strip()
            tds = tr.find_all('td')
            
            if '列車名' in label:
                train_names = [td.get_text().strip() for td in tds]
            elif '列車番号' in label:
                train_nos = [td.get_text().strip() for td in tds]
            elif '運転日' in label:
                for idx, td in enumerate(tds): op_dates_text[idx] = td.get_text().strip()
            elif '併結運転' in label:
                for idx, td in enumerate(tds): coupling_info_raw[idx] = td.get_text().strip()
        
        if not train_names: return []
        
        # 🌟 2. 車種過濾 (白名單)
        VALID_SHINKANSEN_NAMES = ["はやぶさ", "はやて", "やまびこ", "なすの", "こまち", "つばさ", "とき", "たにがわ", "かがやき", "はくたか", "あさま", "つるぎ"]
        valid_indices = []
        for i, tname in enumerate(train_names):
            tno = train_nos[i] if i < len(train_nos) else ""
            if any(valid_name in tname for valid_name in VALID_SHINKANSEN_NAMES):
                # 排除東海道與維修車
                if not (any(tk in tname for tk in ["のぞみ", "ひかり", "こだま"]) or tno.endswith(('A','K'))):
                    valid_indices.append(i)
                    
        if not valid_indices: return []
        
        # 🌟 3. 解析運行日期
        page_dates, variants = parse_calendar_logic(soup, url)
        final_dates_by_train = {}
        for i in valid_indices:
            # 有日曆就以日曆為準：變體頁的運行日可能全落在採集範圍外（空集合），不可退回成每日運行
            if page_dates is not None:
                final_dates_by_train[i] = set(page_dates)
            else:
                op_text = op_dates_text.get(i, "")
                if "土曜・休日" in op_text: final_dates_by_train[i] = set(REF_WEEKEND)
                elif "平日" in op_text: final_dates_by_train[i] = set(REF_WEEKDAY)
                else: final_dates_by_train[i] = REF_WEEKDAY.union(REF_WEEKEND)

        # 🌟 4. 矩陣式逐站解析時間 (處理雙欄位結構)
        stops_by_train = {i: [] for i in valid_indices}
        for row in table.find_all('tr'):
            th = row.find('th')
            tds = row.find_all('td')
            if not th or len(tds) == 0: continue
            
            sta = clean_station_name(th.get_text())
            for i in valid_indices:
                # 每一班車佔 2 個 tds，時間固定在 i*2
                time_idx = i * 2 
                if time_idx >= len(tds): continue
                
                # 取得該格文字並處理換行
                time_txt = tds[time_idx].get_text(separator="\n").strip()
                if not time_txt or any(x in time_txt for x in ["||", "レ", "==="]): continue
                    
                # 🌟 攔截「直通」的視覺符號 (文字或箭頭)
                is_direct = "直通" in time_txt or "└" in time_txt
                
                # 萃取儲存格內所有的 HH:MM
                times = re.findall(r'\d{2}:\d{2}', time_txt)
                
                if not times: continue
                
                arr_str = times[0]
                dep_str = times[-1]
                
                arr = int(arr_str[:2]) * 60 + int(arr_str[3:])
                dep = int(dep_str[:2]) * 60 + int(dep_str[3:])
                
                # 🌟 把 is_direct 標記放進字典裡
                stops_by_train[i].append({"sta": sta, "arr": arr, "dep": dep, "is_direct": is_direct})

        # 🌟 5. 封裝列車資料 (從註腳抓取併結)
        results = []
        for i in valid_indices:
            if not stops_by_train[i]: continue
            tname = train_names[i]
            match = re.match(r'([^\d\sa-zA-Z]+)', tname)
            clean_type = match.group(1) if match else tname
            
            train_obj = {
                "no": train_nos[i],
                "type": clean_type,
                "dates": final_dates_by_train[i],
                "data": stops_by_train[i],
                "url": url,
                "variants": variants if i == valid_indices[0] else [],
                "coupled_with": []
            }
            
            # 抓取併結 (Split) 資訊：只從官方註腳抓
            info_text = coupling_info_raw.get(i, "")
            if "併結" in info_text:
                info_text_half = unicodedata.normalize('NFKC', info_text)
                target_no_match = re.search(r'(\d+[A-Z])', info_text_half)
                if target_no_match:
                    train_obj["coupled_with"].append({
                        "train_id": target_no_match.group(1),
                        "action": "split"
                    })
            
            results.append(train_obj)
            
        # 🌟 6. 處理跨線直通 (Direct) - 完全依賴網頁儲存格上的「直通」標記
        for idx in range(len(results) - 1):
            t_curr = results[idx]
            t_next = results[idx + 1]
            
            # 找找看這台車有沒有哪一站被標記了直通
            direct_stop = next((s for s in t_curr["data"] if s.get("is_direct")), None)
            
            # 如果這台車在某站印了「直通」，它絕對是跟網頁下一欄的車次接續！
            if direct_stop:
                link_station = direct_stop["sta"]
                t_curr["coupled_with"].append({"train_id": t_next["no"], "station_id": link_station, "action": "direct"})
                t_next["coupled_with"].append({"train_id": t_curr["no"], "station_id": link_station, "action": "direct"})
                
        # 大掃除：為了維持 JSON 乾淨，回傳前把內部用的 is_direct 標籤刪掉
        for t in results:
            for s in t["data"]: 
                s.pop("is_direct", None)
            if not t["coupled_with"]: 
                del t["coupled_with"]
            
        return results
    
    except Exception as e:
        print(f"解析 {url} 發生錯誤: {e}")
        return []
    
# ==========================================
# 🔗 拓樸轉換、併結與輸出
# ==========================================
def train_station_order(train):
    """依行駛順序列出停靠站（分岔交會站會在前後兩個 segment 各出現一次，去除重複）"""
    order = []
    for seg in train["segments"]:
        for st in seg["s"]:
            if not order or order[-1] != st:
                order.append(st)
    return order

def infer_coupling_action(train_a, train_b, junction):
    """官網註腳只寫「併結」，從兩車的停靠站推斷是分割 (split) 還是併合 (merge)
    1. 兩車共用的站在交會站之前 → split；在之後 → merge
    2. 支線車常只列出獨走段：有車在交會站始發 → split；有車在交會站終到 → merge
    """
    a, b = train_station_order(train_a), train_station_order(train_b)
    if junction not in a or junction not in b:
        return "split"
    ia, ib = a.index(junction), b.index(junction)
    shares_before = bool(set(a[:ia]) & set(b[:ib]))
    shares_after = bool(set(a[ia + 1:]) & set(b[ib + 1:]))
    if shares_before != shares_after:
        return "split" if shares_before else "merge"
    if ia == 0 or ib == 0:
        return "split"
    if ia == len(a) - 1 or ib == len(b) - 1:
        return "merge"
    return "split"

def apply_coupling_logic(trains):
    print("\n🔗 正在執行全量關聯優化 (時空拓樸純淨版)...")
    
    for t in trains:
        t.setdefault("coupled_with", [])
        t["_sched"] = {s["s"][i]: (s["t"][i*2], s["t"][i*2+1]) for s in t["segments"] for i in range(len(s["s"]))}
            
    for i in range(len(trains)):
        for c in trains[i].get("coupled_with", []):
            if c["action"] != "split": continue 
            if "station_id" in c: continue 
            
            partner = next((pt for pt in trains if pt["no"] == c["train_id"]), None)
            if not partner: continue
            
            # 雙向綁定：只要 A 說跟 B 併結，強制 B 也要說跟 A 併結
            if not any(pc["train_id"] == trains[i]["no"] for pc in partner["coupled_with"]):
                partner["coupled_with"].append({"train_id": trains[i]["no"], "action": "split"})
            
            # 時空推論尋找交會點
            overlap = []
            for st, (arr1, dep1) in trains[i]["_sched"].items():
                if st in partner["_sched"]:
                    arr2, dep2 = partner["_sched"][st]
                    if abs(dep1 - dep2) <= 3 or abs(arr1 - arr2) <= 3:
                        overlap.append(st)
                        
            if len(overlap) >= 1:
                overlap.sort(key=lambda x: trains[i]["_sched"][x][1])
                first_over = overlap[0]
                last_over = overlap[-1]
                
                # 🌟 日本新幹線奇偶律：單數下行(尾端解連)，雙數上行(前端匯合)
                digits = re.findall(r'\d+', trains[i]["no"])
                is_downbound = int(digits[-1]) % 2 != 0 if digits else True
                
                junction = last_over if is_downbound else first_over
                action = infer_coupling_action(trains[i], partner, junction)

                c["station_id"] = junction
                c["action"] = action
                for pc in partner["coupled_with"]:
                    if pc["train_id"] == trains[i]["no"]:
                        pc["station_id"] = junction
                        pc["action"] = action
                
    # 大掃除
    for t in trains:
        if "_sched" in t: del t["_sched"]
        # 保留算好的 split / merge 以及早就寫好的 direct
        t["coupled_with"] = [c for c in t["coupled_with"] if "station_id" in c or c["action"] == "direct"]
        if not t["coupled_with"]: del t["coupled_with"]
            
    return trains

def save_json_per_line(path, data_list):
    with open(path, "w", encoding="utf-8") as f:
        f.write("[\n")
        for i, tr in enumerate(data_list):
            if "dates" in tr: tr["dates"] = sorted(list(tr["dates"]))
            line = json.dumps(tr, ensure_ascii=False, separators=(',', ':'))
            f.write(f"  {line}{',' if i < len(data_list)-1 else ''}\n")
        f.write("]\n")

# ==========================================
# 🚀 主程式
# ==========================================
# ==========================================
# 🚀 主程式 (極速精準優化版)
# ==========================================
def main():
    print(f"🚀 JR 東日本新幹線全量採集啟動 (極速優化版)")
    
    TERMINAL_STATIONS = [
        "1039", # 東京 (下行本陣)
        "350",  # 大宮 (東北 上行 下行)
        "0854", # 新青森 (東北 上行)
        "39",   # 秋田 (秋田 上行)
        "867",  # 新庄 (山形 上行)
        "1137", # 新潟 (上越 上行)
        "1085", # 長岡
        "285",  # 越後湯澤
        "913",  # 仙台 (區間車)
        "1565"  # 盛岡 (區間車)
    ]

    processed_urls, all_raw_results = set(), []
    seed_urls = set()

    # 1. 遍歷所有端點站，蒐集所有的列車連結
    for station_id in TERMINAL_STATIONS:
        padded_id = str(station_id).zfill(4)
        entry_url = f"https://www.jreast-timetable.jp/timetable/list{padded_id}.html"
        
        try:
            res = polite.get(entry_url, headers=HEADERS)
            soup = BeautifulSoup(res.content, 'html.parser')
            
            valid_links = []
            
            # 🌟 核心修正：改為先掃描「每一列 (tr)」
            for tr in soup.find_all('tr'):
                row_text = tr.get_text()
                
                # 判斷這列是不是我們要的新幹線
                if '新幹線' in row_text and '東海道' not in row_text:
                    
                    # 抓出這列裡面所有的按鈕 (通常會有 4 個)
                    links_in_row = tr.find_all('a', class_='fortimeLink')
                    
                    # 🌟 終極剪枝法：我們只要前 2 個按鈕 (純文字時刻表)
                    # 後面的「デジタル時刻表」連看都不看，直接丟棄！
                    for a in links_in_row[:2]:
                        valid_links.append(a)
            
            if valid_links:
                for a in tqdm(valid_links, desc=f"🔍 掃描端點站 {padded_id} ({station_id})"):
                    try:
                        sub_res = polite.get(urljoin(entry_url, a['href']), headers=HEADERS)
                        sub_soup = BeautifulSoup(sub_res.content, 'html.parser')
                        for ta in sub_soup.find_all('a', href=re.compile(r'/train/')):
                            full_url = urljoin(urljoin(entry_url, a['href']), ta['href']).replace("www.jreast-timetable.jp", "timetables.jreast.co.jp")
                            seed_urls.add(full_url)
                    except:
                        continue
            else:
                print(f"⚠️ 警告：端點站 {padded_id} 找不到目標路線")
                
        except Exception as e:
            print(f"無法讀取端點站 {padded_id}: {e}")

    print(f"🎯 共收集到 {len(seed_urls)} 個獨立的列車種子連結！準備深度抓取...")
    
    # ... (下面維持原本的 Queue 與 ThreadPoolExecutor 邏輯不變) ...

    # 2. 深度遞迴掃描變體
    queue = list(seed_urls)
    while queue:
        new_v = set()
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = {executor.submit(fetch_single_train_detail, url): url for url in queue if url not in processed_urls}
            if not futures: break
            for f in tqdm(as_completed(futures), total=len(futures), desc="🚄 正在抓取時刻與變體"):
                url = futures[f]
                processed_urls.add(url)
                
                # 🌟 將回傳的陣列展開
                res_list = f.result()
                if res_list:
                    for res in res_list:
                        all_raw_results.append(res)
                        for v_url in res.get("variants", []):
                            if v_url not in processed_urls: new_v.add(v_url)
        queue = list(new_v)

    # 3. JR 東日本網站沒有只跑 JR 西日本區間的つるぎ，改從おでかけネット補抓
    all_raw_results.extend(odekake.fetch_tsurugi(START_DATE, END_DATE))

    print("\n🗺️ 正在處理拓樸轉換與分類...")
    topo_path = os.path.join(json_dir, "topology.json")
    with open(topo_path, 'r', encoding='utf-8') as f: topo = json.load(f)
    STA_MAP = {clean_station_name(st["name"]): st["id"] for seg in topo["segments"] for st in seg["stations"]}
    LINE_MAP = {seg["id"]: [clean_station_name(st["name"]) for st in seg["stations"]] for seg in topo["segments"]}

    processed_final = []
    for train in all_raw_results:
        stop_dict = {s["sta"]: (s["arr"], s["dep"]) for s in train["data"]}
        segs = []
        for l_id, l_sts in LINE_MAP.items():
            intersect = [s["sta"] for s in train["data"] if s["sta"] in l_sts]
            if len(intersect) < 2: continue
            s_list, t_list, v_list = [], [], []
            for i, s_name in enumerate(intersect):
                s_list.append(STA_MAP.get(s_name, s_name))
                t_list.extend([stop_dict[s_name][0], stop_dict[s_name][1]])
                v_list.append(0 if i == 0 else (3 if i == len(intersect)-1 else 1))
            segs.append({"id": l_id, "s": s_list, "t": t_list, "v": v_list})
        
        if not segs: continue
        d_set = train["dates"]
        if not d_set: continue  # 採集範圍內不運行
        
        if d_set.issuperset(REF_WEEKDAY) and d_set.issuperset(REF_WEEKEND): op = "daily"
        elif d_set.issuperset(REF_WEEKDAY): op = "weekday"
        elif d_set.issuperset(REF_WEEKEND): op = "weekend"
        else: op = "irregular"
        
        item = {
            "no": train["no"], 
            "type": train["type"].strip(), 
            "operation": op, 
            "segments": segs
        }
        
        # 將爬取的車次關聯直接繼承
        # ⚠️ 注意：此時沒有 station_id，稍後的 apply_coupling_logic 會用完美的拓樸 ID 自動填補！
        if "coupled_with" in train:
            item["coupled_with"] = train["coupled_with"]
            
        if op == "irregular": 
            item["dates"] = sorted(list(d_set))
            
        processed_final.append(item)
        
    processed_final = apply_coupling_logic(processed_final)

    # 檔案分流與精確過濾
    wd_final, we_final = [], []
    for t in processed_final:
        if t["operation"] in ["daily", "weekday"]:
            wd_final.append(t)
        elif t["operation"] == "irregular":
            valid_wd = [d for d in t.get("dates", []) if d in REF_WEEKDAY]
            if valid_wd:
                new_t = t.copy()
                new_t["dates"] = valid_wd
                wd_final.append(new_t)
        
        if t["operation"] in ["daily", "weekend"]:
            we_final.append(t)
        elif t["operation"] == "irregular":
            valid_we = [d for d in t.get("dates", []) if d in REF_WEEKEND]
            if valid_we:
                new_t = t.copy()
                new_t["dates"] = valid_we
                we_final.append(new_t)

    output_dir = os.path.join(json_dir, "timetable")
    os.makedirs(output_dir, exist_ok=True)
    save_json_per_line(os.path.join(output_dir, "timetable_weekday.json"), wd_final)
    save_json_per_line(os.path.join(output_dir, "timetable_holiday.json"), we_final)

    print(f"\n🎉 採集完成！平日：{len(wd_final)} 班次，假日：{len(we_final)} 班次")

if __name__ == "__main__":
    main()