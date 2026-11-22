# CLAUDE.md — 北陸 全線（組合系統）

**沒有自己的時刻表或拓樸**：只有 `json/setting.json`，用 `compose` 把各營運商系統拼成一張運行圖
（`main.js::setupComposite / fetchComposedDay`，通用能力，非路線特判）。

成員：ハピラインふくい、IRいしかわ鉄道、あいの風とやま鉄道、JR西日本（只取 七尾線・城端線・氷見線）。

## setting.json 欄位

- `compose: [{path, segments?}]`：成員系統；`segments` 為白名單，白名單外的段在組合視圖裡當 is_other（只列面板）。
- `station_links: {成員站id: 合併後站id}`：境界站（大聖寺、倶利伽羅、津幡、高岡）在各成員的 id 不同，
  對到同一個 id 才能接續/偵測分岔。重新產生方式：依站名比對各成員拓樸（先列成員優先），見本系統建立時的腳本思路。
- `view_presets` 的 segment id 為 `成員目錄名/原 id`（如 `IR_Ishikawa/ir_ishikawa_line`）。
- 日曆用組合系統自己的 `data_fetch_strategy`/`calendar_type`；各成員仍依**自己的** setting 決定讀哪個檔。

## 合併規則（main.js）

1. 成員班表各自依日期過濾，segment id 加成員前綴、站 id 套 `station_links`。
2. 成員的 is_other 段若整段都在組合拓樸的同一 segment 上 → 轉成一般段（JR 七尾線車的 IR 金沢–津幡）。
3. 同一班直通車在兩個成員各有一份 → 以「車次（| 之前）＋ 同站時刻差 ≤1 分」合併，重複區間只留站較完整者。

## 注意

- 成員資料更新後組合視圖自動跟著更新，不需重建。
- 特急能登かがり火 不停津幡：JR_West 的 `patch_ir_through.py` 在津幡補通過點，IR 區間才能與七尾線段相接。
