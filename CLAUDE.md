# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 部署

**正式環境**：[https://ethanhung33.github.io/TRA_Visualization/](https://ethanhung33.github.io/TRA_Visualization/)
透過 GitHub Pages 部署，`main` branch 的內容即為線上版本。開發時在獨立 branch（如 `train-split`）進行，完成後才合併至 `main`。

## Commands

**啟動前端（本地開發用）**
直接用瀏覽器開啟 `index.html`，或透過任意 HTTP server 服務：
```
py -m http.server 8080
```
然後開啟 `http://localhost:8080`。

**爬取時刻表資料**（各路線腳本不同，需進入對應目錄執行）
```
# 台鐵（ODS 開放資料 JSON，約 60 天；可帶日期參數如 20261001）
py data/Taiwan/TRA/script/timetable.py
# 台鐵官網爬蟲（備援，ODS 範圍外的日期）
py data/Taiwan/TRA/script/timetable_web.py

# 高鐵
py data/Taiwan/HSR/script/fetch_and_transform_hsr.py

# 捷運（TDX，需要 TDX_CLIENT_ID、TDX_CLIENT_SECRET；TYMC 桃園機場捷運、TRTC 臺北捷運、NTMC 新北捷運、KRTC 高雄捷運、TMRT 臺中捷運）
py data/Taiwan/TYMC/script/timetable.py
py data/Taiwan/TRTC/script/timetable.py
py data/Taiwan/NTMC/script/timetable.py
py data/Taiwan/KRTC/script/timetable.py
py data/Taiwan/TMRT/script/timetable.py    # 沒有時刻表，依班距預估

# 荷蘭（GTFS，全國鐵路；流程見 data/Netherlands/Rail/CLAUDE.md）
py data/Netherlands/Rail/script/timetable.py

# 義大利（GTFS、NeTEx 與 PDF 手動下載到 raw/；流程見 data/Italy/Rail/CLAUDE.md）
py data/Italy/Rail/script/convert_timetable.py

# 日本各路線
py data/Japan/<路線>/script/timetable.py
```

**壓縮時刻表**（重轉任何班表後都要執行，再 commit `.bin`，否則線上仍是舊班表。放在 `neighbour.py`、`through_types.py` 等會改 JSON 的工具之後；`update.ps1` 會自動壓縮，但不會 commit）
```
py tools/pack_timetable.py                  # 只重做 JSON 比 .bin 新的
py tools/pack_timetable.py --unpack         # 從 .bin 還原本機缺少的 JSON（剛 clone 下來時先執行）
```

**備份原始爬蟲資料**（`raw/` 底下的 `raw_*.json` 等；`main` 不追蹤，備份在 `raw-data` 分支）
```
py tools/raw_data.py save                   # 重爬後執行，再 git push origin raw-data
py tools/raw_data.py restore                # 還原本機缺少的檔案（剛 clone 下來、要重轉班表時）
```
`save` 只新增與更新：本機刪掉的檔案仍留在分支上，`restore` 會再還原回來；真的不要的檔案得另外從 `raw-data` 分支移除。

**更新可用日期清單**
```
py data/Taiwan/TRA/script/available_date.py
```

**產生路網圖車站座標**（`Taiwan/TRA`、`Taiwan/HSR` 用 TDX；`Japan/<路線>` 用 Wikidata）
```
py tools/build_station_geo.py Taiwan/TRA     # 抓經緯度並自動排示意圖
py tools/schematic_layout.py Taiwan/TRA     # 只重排示意圖
```

**更新首頁的觀光列車清單**（觀光列車的行駛日或班表有變後）
```
py tools/build_tourist.py
```

**更新全日本路網圖的索引**（新增系統、改站或重爬時刻表後）
```
py tools/build_network.py Japan          # 臺鐵、高鐵、捷運則是 Taiwan
```

## 架構概覽

本專案採用三層資料驅動架構：

```
Python 腳本 → JSON 靜態資料 → 前端 Canvas 渲染
```

### 資料層 (`data/<國家>/<路線>/`)

每個路線目錄的結構：
- `json/topology.json` — 路線拓樸（車站清單、里程、分岔/環狀連通性）
- `json/setting.json` — 視覺設定（車種顏色、view presets、時區、日曆類型）
- `json/timetable/timetable_YYYYMMDD.json` — 每日編譯後時刻表（整季共用的是 `timetable_weekday/holiday.json`，全年一份的是 `timetable_all.json`）。
  只存在本機，`.gitignore` 排除；所有腳本與工具都讀寫這份
- `json/timetable/timetable_*.bin` — 上面 JSON 的壓縮版，前端讀的是它；由 `tools/pack_timetable.py` 產生，要提交，不可手改
- `json/available_dates.json` — 可用日期清單
- `json/schematic_spec.json` — 手寫的示意路網圖版面（選用；格點折線 + 支線方向，見 `tools/schematic_layout.py` 檔頭）。沒有此檔時以約束圖自動排版：只用相對關係（各交會站的環繞順序、相鄰站的左右上下）與站數，LP 求解（需 scipy）
- `json/stations_geo.json` — 車站經緯度與示意座標 `schematic`／轉角 `schematic_bends`（選用）。有此檔才顯示「🗺️ 從路網圖選線」；刻意不放進 topology.json，因為 `build_topology.py` 重新產生時會整份覆寫
- `script/` — 爬蟲與資料轉換腳本；手工整理的對照表也放這裡（要提交）
- `raw/` — 原始檔，`.gitignore` 以 `data/**/raw/` 排除，網站上沒有。分兩種：
  - 爬下來的 `raw_*.json`（以及高鐵的 `timetable_*.json`、JR 西日本的 `data_new.json`）：重爬很慢，備份在 `raw-data` 分支，由 `tools/raw_data.py` 存取。
    不要直接 `git switch raw-data`，切回來時 git 會刪掉本機的檔案
  - 下載來的 GTFS、NeTEx、PDF 與解析暫存檔：只存在本機，所以下載網址要寫在該系統的 `CLAUDE.md`，以後可能抓不到的檔案另外備份

`data/global.json` 定義所有國家與路線的入口清單（`is_active` 控制首頁是否顯示；`network_only: true` 則不列按鈕，只出現在全國路網圖與查詢，如班次全是預估的臺中捷運）。首頁一國一張卡片（`makeCountryCard`）：
直接列 `systems` 的國家是小卡片；改用 `groups` 依地區分組的國家（日本）排最後、佔滿整列，一次只列出一個地區，並記住上次看的地區。

**組合系統**：`setting.json` 有 `compose`（成員系統清單）＋ `station_links`（境界站 id 對應）時，
前端把多個營運商系統拼成一張運行圖，本身不放時刻表/拓樸（範例 `data/Japan/Hokuriku/`）。
**`strict_segments`**（view preset，選用）：只畫跑在本視圖 segment 上的列車段；預設依站 id 畫，同站的他線列車也會出現。
**`separate_track: true`**（topology segment，選用）：與別的路段起訖站相同、但走不同軌道（藤城支線與經新函館北斗的本線）。運行圖與停站圖在這段只算真的跑在它上面的車，跑在它上面的車也不畫進沒有這段的視圖（兩端斷開）；沒有標記時，里程相近的並行線列車會直接連過去。
**`map_transfers`**（setting.json，選用）：只在路網圖相連的轉乘站對（虛線），運行圖不受影響。
相連的站算同一站（選線、查詢都視為同一點）；第三項寫 `"walk"` 則只算步行轉乘：可以換線，但各自是獨立的站，用在同一條線上的兩站（東京↔大手町）。`network.json` 的 `transfers` 格式相同，`walk` 由 `build_network.py` 自動判斷。
**`map_color: [深色, 淺色]`**（topology segment 或組合成員，選用）：路網圖上該段的線色（組合系統依營運商上色）。
**`map_style`**（topology segment 或組合成員，選用）：路網圖上的線條樣式：`plain` 一般實線（預設）、`thick` 粗實線、`thin` 細實線、`ticks` 細線加橫紋、`rail` 黑白相間的鐵路符號（新幹線，會影響找路）。
全國路網圖以樣式代表種類（新幹線、JR、私鐵、地鐵、路面電車）、以顏色代表公司：寫在 `network_spec.json` 的 `style`、`segment_styles`（個別路段）、`line_kinds`（圖例）。地鐵的成員設 `line_colors: true`，各線改用自家 `topology.json` 的 `map_color`。
**國定假日**：`setting.json` 的 `holiday_calendar`（如 `data/Japan/holidays.json`）列出的日期讀休日檔。年末年始跑土休日班表的公司用 `holidays_yearend.json`。臺灣的在 `data/Taiwan/holidays.json`（只列平日放假的日子，含補假；目前到 2027 年，每年要手動補）。
**`service_calendar`**（setting.json，選用）：行駛日零散、車次又多的系統，把全年的車放在一份 `timetable_all.json`（`SINGLE_FILE`），
各車次以 `service` 指向這個檔案裡的行駛日位元表（範例 `data/Netherlands/Rail/`，全年 7 MB；逐日存檔會是數百 MB）。
**`area`**（topology 車站，選用）：有畫在運行圖上、但屬於別的地區的站（如「境外」的 Antwerpen）；列車面板用藍框、直達圖用「以下 ○○」標出，與同名的 `is_other` 段併在同一框。
**`timezone`**（setting.json，選用）：IANA 時區名稱，給有夏令時間的地區；載入時換算成 `timezone_offset`，「今天」也改用當地日期。
**行駛日**：`dates`／`exclude_dates` 只在 `calendar_type: WEEKDAY_BITMAP` 生效，`WEEKEND_SELECT` 會忽略。
**`day_kind`**（車次，選用）：`"saturday"`／`"holiday"`，給週六與假日班表不同、但同放在休日檔的車（範例 `data/Japan/Toei/`）。國定假日落在週六時算 `holiday`。
**`service_days`**（車次，選用）：平日檔、假日檔還要再細分時，列出行駛的日子（1～7＝星期一～日，8＝國定假日；範例 `data/Taiwan/KRTC/`）。
**`.bin` 班表**：格式見 `tools/pack_timetable.py` 檔頭，由 `core.js` 的 `unpackTimetable` 解碼；下載量約為 gzip 後 JSON 的三成，解碼也比 `JSON.parse` 快。時刻只存到 0.01 分。
在 localhost 若 JSON 比 `.bin` 新（或還沒有 `.bin`），會改讀 JSON 並在主控台警告；線上只有 `.bin`。需要 `DecompressionStream`（Chrome 80、Safari 16.4、Firefox 113 以上）。
2026-12 以前的 commit 有提交這些 JSON 與原始爬蟲資料：切到那些舊分支再切回來，git 會刪掉本機的檔案，用 `--unpack` 與 `raw_data.py restore` 還原。
**快取**：`index.html` 以 `core.js?v=…`、`main.js?v=…`、`style.css?v=…` 引用；改了哪個就換哪個的版本號（改 `transfer_worker.js` 則換 `core.js` 的，worker 沿用它），
否則瀏覽器（GitHub Pages `max-age=600`、手機更久）會用舊檔配新資料（曾造成組合系統新幹線全變白色）。
**組合系統路網圖**：`py tools/compose_topology.py Japan/Hokuriku` 產生合併拓樸（只給離線工具用，前端不讀），
再跑 `build_station_geo.py`；示意圖版面手寫在該目錄 `schematic_spec.json`。
**全國路網圖**：`data/global.json` 國家層級的 `network`（名稱＋`network.json` 路徑）→ 首頁顯示入口。前端直接讀各系統的
`topology.json`、`stations_geo.json`，不複製；`network.json` 只有線色、跨系統轉乘站、車站重要度，由 `tools/build_network.py`
依手寫的 `data/Japan/network_spec.json` 產生。站 id 一律加前綴「系統目錄名/原 id」，因為不同公司的站碼會重複（叡山與近鉄都有 E01）。
異名或距離較遠的轉乘站手寫在 `extra_transfers`（最後加 `"walk"` 則只算步行轉乘）；同名且 0.5 km 內的自動配對。`detour` 是找路成本倍率（班次少的路線較高）。
**全臺路網圖**（`data/Taiwan/network_spec.json`）：與日本同一套，另外用到幾個選用欄位：`limited_dates`（只能選每日一檔的成員都有的日期，讀 `available_dates.json`；成員由 `build_network.py` 標 `dated`，捷運這種平日／假日兩檔的不限制）、
`through: false`（沒有跨公司直通車，不合併；臺鐵與高鐵會剛好同號）、`transfer_walk`（換公司多加的步行分鐘，預設 5）、`transfer_minutes`（指定兩家之間改用幾分鐘，如北捷↔新北捷；會寫成轉乘對的第三項）、成員的 `name_prefix`（與別站同名又不是同一站的站加上前綴，寫進 `names`；目前沒有系統使用，同名站一律照原名，查詢選單的站名下方會標公司）。
高鐵的 `setting.json` 有 `label_prefix`：只有車次、沒有車種的系統，在全國查詢裡標出是哪家的車。
**全國路網圖選線**（`NetworkMap.applyNetworkPath`）：路徑只經過一家公司就直接開該系統；跨公司則臨時產生一份組合設定交給 `init(path, given)`，
不存檔。與北陸那種固定組合的差別是 `prefix_ids: true`（站 id 加系統前綴，`station_links` 只連路徑上換公司的同名站）。
**跨公司直通車合併**（`mergeComposedTrains`）：先比車次＋同站同時刻，且相符站之間要走同一條路（`sameWay`，否則平行路線的同名站會誤接）；車次不同的（近鉄↔阪神↔山陽）由 `joinByForeignStops` 以他社區間的停靠時刻配對，
所以轉換腳本的 is_other 段要有 `system_path` 與正確的站名、時刻（ヶ／ケ、簞／箪 視為同字，`plainName`）。
一家公司把同一班車拆成兩筆時，要用 `coupled_with` 互標 `direct`，合併時才不會當成兩班。
兩家的車種名稱不同時，各區間記在 `seg._type`、依序列在 `train._types`，畫線顏色、方案標籤、資訊面板照區間顯示。
**全國轉乘查詢**（`TransferUI.openNation` → `transfer_worker.js`）：站 id 與全國路網圖相同（「系統目錄名/原 id」）。`systemsBetween` 以里程挑出沿途可能用到的公司，
worker 只載入那些、用 `prefix_ids` 組合成一份班表再查；符合時間條件的方案不到 3 個就接上隔天（查抵達則前一天）的班表，最多 3 天，時刻以查詢當天 0:00 起算、可為負或超過 1440。
方案在運行圖上一天一張，由 `NetworkMap.composeAlong` 組出沿途公司的臨時系統（`start_date` 指定日期、`network_country` 讓側欄的轉乘查詢改查全國）。
`network_spec.json` 的 `transfer_filters` 定義可排除的車種大類，新系統若有需要特急券的車種要補進去。
**等時圈**（路網圖點車站 →「⏱️ 等時圈」，全國與單一系統都有，組合系統除外；單一系統以 `config.scope` 與全國的班表分開；`NetworkMap` 的 `iso`、worker 的 `reach`、`TransferSearch.reachFrom`）：從一站某時刻出發，正向掃一遍當天班表得到各站最早抵達時刻（含等車與轉乘），
以及搭得到的車跑過的停車區間（`hops`）。`buildIsoPieces` 把區間拆到每一小段軌道，記下最早何時走到；拉桿只決定畫到第幾分鐘，不重算，路線就隨著拖曳往外長。一次算到 `ISO_MAX`（8 小時）。
快車會先經過、但停不了的站，所以線到了而車站還是灰的是正常的。要載入哪些公司由 `systemsWithin` 以里程上限估算。
驗算時拿 `searchIndex` 比對要先把 `TRANSFER_WORTH` 設為 0，否則它會略過多轉一次只快幾分鐘的走法。
**經由站**（`TransferSearch.searchChain`、worker 的 `searchVia`）：各段分開挑公司與日期，先往前逐段找最早到得了的班次決定各段載入哪幾天，再從最後一段往回算全程的方案。
所以很遠的行程加經由站會變快，也能超過單次查詢的天數與轉乘次數（全程最多 30 次）。停留 0 分＝只經過，可以坐同一班車過去、不算轉乘；各段的班表是分開合併的，
留下的主鍵不一定相同，以合併時記下的全部原始主鍵 `_nos` 認同一班車。worker 的 `datasets` 只留最近一次查詢用到的班表。
**`gap`**（view preset 的 lines 元素，km，選用）：與前一段之間留白，換到不同名的車站時兩個站名才都印得出來。
**`scale`**（view preset 的 lines 元素，選用）：該段的縱向比例，1＝照里程。跨公司選線與全國轉乘由 `balanceScales` 自動算：
各系統的平均站距相差 5 倍以上時（新幹線＋在來線）縮短站距大的那幾家，否則在來線會擠成一條；其餘路線不縮放。
**`tools/neighbour.py`**：直通車的他社區間若對方已收錄，就從對方的成品班表取（JR_East⇄Tokyo_Metro、JR_East←Odakyu、近鉄←阪神）；對方重轉後要跟著重跑。
**`tools/tourist_trains.py`**：駅探沒有列出的觀光列車（ろくもん、雪月花、おれんじ食堂、かんぱち・いちろく、或る列車、四國的小火車、TOHOKU EMOTION、丹後くろまつ、一万三千尺物語、瑞風、ななつ星、四季島、THE ROYAL EXPRESS 等），時刻與行駛日手寫在各系統的 `script/tourist_trains.json`，
加進平日、假日兩檔；轉換腳本最後會自動呼叫。已公布停駛的車寫在同一檔的 `cancelled`，抓來的行駛日不完整時用 `redate` 整個換掉。各公司公布新的運行日後改 JSON，再跑 `tourist_trains.py` → `build_setting.py` → `pack_timetable.py`。
**首頁的觀光列車分頁**（`main.js` 的 `TouristTrains`；`data/global.json` 日本的 `tourist` 分組）：清單手寫在 `data/Japan/tourist_spec.json`（名稱、區間、系統、班表裡的車種名稱），由 `tools/build_tourist.py` 從班表算出行駛日，寫成 `data/Japan/tourist.json`。
改了行駛日、重轉有觀光列車的班表、或清單有增減後都要重跑（需要本機 JSON），否則首頁的「下次行駛」是舊的；車種名稱對不上班表時會警告。點下去開在下一個行駛日，路線是它全部行駛日走過的區間（整團行程只放當天的，在圖上改日期時由 `dateChanged` 換成那天的；沒開的日子在下方面板寫出最近的行駛日），支線排在分岔站那一側；`systems` 列了兩家以上的會臨時組合成一張圖。
卡片圖片（選用）：原圖放 `data/Japan/raw/tourist/<列車名稱>.jpg`（不提交），`build_tourist.py` 裁成 16:9 縮圖存到 `data/Japan/tourist_images/`（要提交），沒有圖的列車只顯示文字。預設取正中間，車被裁到時在 `tourist_spec.json` 寫 `image_crop`（格式見工具檔頭）。
**`train`**（view preset 的 lines 元素，選用）：這段只給哪些車次畫（一個或多個；由下往上走的另列在 `up`）。觀光列車照一般排法會斷成兩截時（ふたつ星 繞一圈、しまかぜ 三個起點），`build_tourist.py` 的 `unfold` 改成每條行車路徑各排一條連續的縱軸，共用的路段重複出現，以 `gap` 隔開，`routeOf` 只留當天有車的那幾條。整團行程當天的區間排不成一條時（四季島 上野→宇都宮→小山→岩瀬），`build_tourist.py` 的 `follow` 改照行駛順序排縱軸，走兩次的路段出現兩次，該車次一路往下畫；其他列車在重複的路段每次都畫（`drawTrains` 的 `passes`）。`stops` 是該車的停靠站（站名優先印）；`idle: true` 是前後兩筆之間沒有時刻的回送，補上最短的路讓縱軸連續，運行圖畫虛線。
**`fixed`**（同上）：方向已排好，不自動翻轉。
**`tour_only`**（車次，選用）：只賣整團行程的列車（瑞風、ななつ星、四季島、一万三千尺物語、THE ROYAL EXPRESS），只畫在運行圖上，轉乘查詢、等時圈、直達圖都略過。多日行程一天一筆，夜間與回送等沒有時刻的區間直接斷開。
瑞風的時刻與出發日是官方的；四季島的時刻來自整理網站、已與官方行程頁的概略時刻核對，出發日只有整理網站；ななつ星的時刻與出發日都只有整理網站。三者都只收到 2027 年 2～3 月，之後行程改版、時刻未知，公布後要補。THE ROYAL EXPRESS（伊豆急、JR 東日本）官方只有起訖的概略時刻，只畫載客的站、之間直線相連，伊豆高原 的時刻部分是推估，見 `data/Japan/Izukyu/CLAUDE.md`。
**`tools/through_types.py`**：直通車各區間的種別（都營、Metro、東急、京急、京成、京王、小田急、東武、西武；任一家重轉後都要最後再跑一次，可重複執行）。
都營、Metro 標的是下一家公司的種別，自家區間每站都停的改成 `type: "各駅停車"`、原標示留在 `label`；沿途種別不只一種時把 `[種別, 公司簡稱]` 依序寫進 `_types`（面板標題「各駅停車 908K – 急行（東急）」），畫線與篩選仍看 `type`。
簡稱取自 setting.json 的 `short_name`；自家班表沒有的種別，標題顏色寫在 `through_color`（不會出現在車種篩選）。
**共用工具**：`tools/tdx.py`（TDX 捷運：下載、把沒有車次的各站時刻串成列車，並剔除與前後站矛盾的錯誤時刻；`make_trains` 等整套轉換由各家共用）、`tools/ekitan.py`（駅探爬蟲＋轉換，日本線；直通他社的站名用 `neighbor_stations()` 讀對方拓樸）、`tools/wiki_topology.py`（單線系統的維基拓樸）、`tools/opday.py`（「運転日」文字 → 實際行駛日）。

### 前端層（`core.js`＋`main.js`＋`transfer_worker.js`）

- `core.js`：不碰畫面的共用邏輯（讀班表 `fetchSystemDay`、組合系統合併、時刻整理、`TransferSearch`）。用到的 `topology`、`settings`、`timetable`、`holidaySet` 由載入它的一方宣告；不可使用 `document`/`window`，因為 worker 也載入同一份。
- `transfer_worker.js`：全國轉乘查詢的背景程式，見下方「全國轉乘查詢」。
- `main.js`：其餘全部，主要區塊：

| 區塊 | 功能 |
|------|------|
| 全域變數 / CONFIG | Canvas 縮放、padding、攝影機座標 |
| `init(systemPath)` | 載入路線（讀取 topology + setting + timetable） |
| `buildLookupY()` | 將 topology segment 的里程轉換為 canvas Y 座標 |
| `drawFrame()` | Canvas 主繪製迴圈（分層：lines → trains → labels） |
| `getProcessedSegments()` | 根據 view preset 處理路線分岔/截取/反轉 |
| `calculateStationWeights()` | 計算各站停靠次數，用於站名 Greedy Label Placement |
| 互動事件（click/mousemove/touch） | 列車/車站選取、拖曳、縮放 |
| 搜尋系統 | 關鍵字搜尋列車與車站、SearchHistoryManager |
| 底部面板 | 選取列車/車站後的詳細資訊面板 |
| `NetworkMap` | 路網圖選線：拖出的車站路徑 → `{id, from, to}` 索引切片 → 動態 preset `__custom_path` → `handleRouteSwitch`。`openNetwork()` 是全國路網圖，不分模式：點站列出路線（點路線開啟該系統），從車站拖曳則選線，可跨公司。`findOptions()` 列出起訖相同的幾種走法。自動找路以經過車站最少優先（`stopCost`），滑過的站記在 `vias`、整段重算（`routeVias`），滑過站多的線的中間站就會改走那條；指標離原路線較近的（並行線擦到）不算 |
| `TransferSearch`（core.js） | 轉乘搜尋演算法（狀態存在數值陣列，全日本約 60 萬個區間也只要約 0.5 秒）：從迄站反向 profile Connection Scan（有經由站時一段接一段往回算），得到全天各轉乘次數（不限時最多算到 20 次）的最佳方案；`coupled_with` 視為不必下車，`map_transfers` 相連的站可步行轉乘，略過 `is_other` 段 |
| `TransferUI` | 轉乘查詢視窗，單一系統與全國（`nation`）共用；「在運行圖顯示」共用 `__custom_path` preset，並由 `redrawAll` 呼叫 `drawOverlay()` 標出搭乘區間與轉乘點 |
| `ViewHistory` | 上一頁／下一頁：一步＝看的東西變了（系統、日期、路線、選取、過濾、車種、開著的視窗），拖曳縮放只更新目前這一步。`redrawAll` 結尾與 `.info-modal` 的 `style` 變動會觸發 `note()`，比對 `capture().key` 後才記錄，所以新功能通常不必自己呼叫；新增會改變畫面的狀態時，要同時加進 `capture()`（含 `key`）與 `restore()`，新視窗用 `.info-modal` 並在 `reopen()` 補上重新打開的方法。以 `pushState` 與瀏覽器歷史同步，最多留 60 步；重新整理後舊的步驟一律回首頁 |
| `CoupledRuns` | 併結：班表把併結區間只記在主車次上（はやぶさ 記全程、こまち 只記 盛岡～秋田），這裡算出另一班掛在主車次上走的區間；停站圖與直達圖都靠它把兩個車種都算進去 |
| `StopPattern` | 停站圖：由當天時刻表統計目前視圖各車種的停靠比例，畫成車種×車站的對照圖 |
| `DirectMap` | 直達圖（車站面板的按鈕）：從本站不換車能到的站疊成樹，依出發方向分頁，各站標出指定時刻以後最早抵達的那班車。通過站由拓樸補上（很多系統的班表省略通過站），他社區間讀 `system_path` 的拓樸，沒收錄的公司以停站最多的列車當站序；`rejoin()` 把分開又會合的路（山線／海線）接回主線，環狀線的兩個方向不合併。以站名認站，但他社區間裡與自家車站同名的站算另一站（key 為「池袋@東京メトロ」），除非該公司的區間用自家站碼記過它、它接著自家區間，或連續兩站在自家路線上也相鄰（共用軌道）。`coupled_with` 接續的車視為同一班 |

### 時刻表 JSON 格式（本機；前端解開 `.bin` 後也是同樣的內容）

編譯後的時刻表以「車次為中心」儲存：
```json
{
  "train_number": "1234",
  "type": "自強",
  "direction": "north",
  "segments": [
    {
      "id": "segment_id",
      "s": ["stationId1", "stationId2"],
      "t": [dep1, arr2, dep2, arr3],
      "v": [0, 0, 2]
    }
  ]
}
```
- `s`：車站 ID 陣列
- `t`：時間陣列（分鐘，每站兩個值：到達/出發），長度為 `s.length * 2`
- `v`：停靠類型（`0` = 一般停靠，`2` = 通過不停）

### 拓樸類型

`setting.json` 中 `view_presets` 的 `view_type`：
- `CIRCULAR`：環狀線（如台鐵環島），Y 軸首尾相接，`loopHeight` 控制一圈高度
- `LINEAR`：線性路線，Y 軸上下為終點站

分岔路線（如山線 + 海線）透過 `getProcessedSegments()` 自動偵測交會站並處理方向翻轉。

### 日曆類型

`setting.json` 的 `calendar_type`：
- `WEEKDAY_BITMAP`：以 1-7 代表星期幾篩選班次（台鐵）
- `SERVICE_GROUP`：以平日/假日群組篩選（高鐵）

### 新增路線

1. 在 `data/<國家>/<路線>/json/` 建立 `topology.json`、`setting.json`
2. 撰寫 `script/timetable.py` 產生 `timetable_YYYYMMDD.json`
   再執行 `py tools/pack_timetable.py <國家>/<路線>` 壓成前端讀的 `.bin`
3. 在 `data/global.json` 新增路線項目（`is_active: true`）
4. 前端 `index.html` 視需要新增對應按鈕，觸發 `init('data/<國家>/<路線>/')`
5. 執行 `py tools/subset_font.py` 重新產生字型子集（`fonts/GlowSans-subset.woff2` 只含已收錄的字，新站名若有新字會改用系統字型顯示；字有增減時會一併換掉 `style.css`、`index.html` 裡的字型版本號，兩個檔案都要提交）
6. （選用）在 `tools/build_station_geo.py` 的 `SOURCES` 加上該系統的座標來源並執行，產生 `stations_geo.json` 以啟用路網圖選線
7. 日本系統：在 `data/Japan/network_spec.json` 的 `members` 加上線色與線條樣式 `style`（私鐵不必寫）（必要時補 `extra_transfers`），執行 `py tools/build_network.py Japan`

### 注意事項

- `KANJI_MAP` 統一處理日文漢字與繁體字轉換（用於搜尋正規化）
- `junctionCache` 快取分岔站的 Y 座標計算結果
- 列車 hit detection 透過 `_hitPoints` 麵包屑陣列（`null` 代表線段斷開）
- 所有時間單位為「分鐘」（0 = 凌晨 0:00，`TOTAL_MINUTES = 1560` 表示支援到隔日 26:00）
