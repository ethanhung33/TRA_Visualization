# 荷蘭鐵路

NS、Arriva、Blauwnet、RRReis、R-net 與跨境列車放在同一個系統：各家共用同一批軌道和車站，資料也已經整合好。

## 資料來源

[gtfs.ovapi.nl](https://gtfs.ovapi.nl/nl/)（全荷蘭 GTFS，約 230 MB，涵蓋到當年度改點前一天）。可自由使用，但不得冒充業者。
對方要求 User-Agent 說明用途、用 `If-Modified-Since`；班表一天最多更新一次，不要頻繁抓。

## 更新流程（在 repo 根目錄）

```
py data/Netherlands/Rail/script/timetable.py           # 下載（沒有新版就略過），抽出鐵路部分到 raw/（不進版控）
py data/Netherlands/Rail/script/build_topology.py      # 有新站或新路線才需要；會列出沒收到的邊與車站
py data/Netherlands/Rail/script/convert_timetable.py   # 時刻表、行駛日表、可用日期
py data/Netherlands/Rail/script/build_setting.py       # 改視圖或顏色時
py tools/build_station_geo.py Netherlands/Rail         # 拓樸有變時（主控台非 UTF-8 時先設 PYTHONUTF8=1）
py tools/validate_system.py data/Netherlands/Rail --timetable-sample 0
```

## 重點

- **路網圖是推出來的**（`feed.py`）：GTFS 只有停靠站，但有每班車的累計里程。相鄰停靠由短到長放進圖裡，
  已有差不多長的路就表示中間有通過站。`build_topology.py` 的 `LINES` 只寫起訖與必經站。
- **走哪條路看里程**（`Feed.route`），不是取最短路，所以繞道的車（Amsterdam–Utrecht 經 Hilversum）會畫對。
  例外是 Rotterdam–Antwerpen：新舊兩線里程幾乎一樣，中途不停車的一律當作走 HSL（`_prefer_hsl`）。
- **HSL 不經過 Breda 站**：`hsl` 是 Rotterdam–Noorderkempen–Antwerpen，停 Breda 的車走 `hsl_breda`、`hsl_breda_be`。
- **Bodegraven–Alphen a/d Rijn** 有鐵路，但 2026-12 的班表整年沒有列車，里程用直線距離估（`EXTRA_EDGES`）。
- **境外**只收到第一個交會站（Emmerich、Gronau、Bad Bentheim、Leer、Kaldenkirchen、Aachen、Liège、Antwerpen），
  再過去列為 `is_other`；境外的當地列車不在這份資料裡。境外里程與座標常是 0，不可信時用直線距離估。
- **站 id** 是荷鐵的車站代碼（`UT`、`ASD`），取自 `stops.txt` 的 `zone_id`；`stop_id` 每次更新都可能變。
- **營運日**從 4:00 起算，凌晨的車記為 24:xx 以後。
- 同一天有兩班同號的（分段記錄），後面的車次加 `|2`。
- 不收保存鐵路 Miljoenenlijn（沒有車站代碼，也不與一般路網相通）。
- 途中分割、併結的列車沒有標記（`coupled_with`），各車次分開畫。
