# CLAUDE.md — 西日本旅客鉄道 (JR West)

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`
- **view_type**: 主要 `LINEAR`，大阪環状線為 `CIRCULAR`
- **時刻表策略**: `WEEKEND_FILE`（weekday / holiday 兩個固定檔）

## 路線結構

JR 西日本路網廣大，涵蓋東海道・山陽本線、山陰本線、紀勢本線等幹線及數十條支線。設有 `osaka_circular` view（大阪環状線 CIRCULAR 類型）。

智頭急行線（上郡–智頭）屬外部路網，在 `convert_jrwest.py` 中以 `OTHER_LINES` 字典臨時注入路線圖，輸出的 segment 會含 `is_other: true` 與 `system_path` 欄位。

## 時刻表爬取

**此系統分為兩步驟**，爬取與格式轉換分離：

### 步驟一：爬取原始資料

原始資料存放於 `json/data_new.json`（格式與腳本待確認），需先另行執行爬蟲取得。目前 `convert_jrwest.py` 直接讀取此檔，不包含下載邏輯。

### 步驟二：格式轉換

**腳本**: `script/convert_jrwest.py`

**執行**:
```
py data/Japan/JR_West/script/convert_jrwest.py
```

**輸出**:
- `json/timetable/timetable_weekday.json`
- `json/timetable/timetable_holiday.json`

## 特殊邏輯

### 大阪環状線 × 大和路線拓樸修補

大阪環状線（`osaka_loop_line`）與大和路線（`yamatoji_line`）在「今宮」站連通，但停靠清單中不一定有今宮。當偵測到相鄰兩站分屬這兩條線時，自動插入「今宮」通過站，依里程比例插值時間（`KM_MAP`）。

### 直通運轉配對

原始資料含 `直通運転` 欄位記錄接續車次號碼。轉換時逐一尋找接續車次，比對首末站是否相符，相符則在雙方的 `coupled_with` 中記錄 `action: "direct"` 與交會站 ID。

### 不規則日期解析 (`parse_japanese_dates`)

部分班次的運行日為日文字串（如「5月3日・4日・5日」或「6月1日～6月30日」），透過正規表示式解析月份與日期範圍，轉換為 `YYYY-MM-DD` 陣列。

### 空間分群防重複

同一 `no`（車次號碼）＋同一 `op_type` 的多段停靠（因多路線頁面重複）以「空間連通性」分群：車站集合有交集的 chunks 合併為同一班車，避免同班車被切成多個物件輸出。

### 輸出格式擴充

平日/假日分流依 `_is_wd`/`_is_we` 旗標判斷；irregular 班次保留 `dates` 陣列，其餘班次刪除。`coupled_with` 若為空陣列則刪除。

### 七尾線的 IR／のと鉄道 區間（`patch_ir_through.py`）

`data_new.json` 只有 JR 區間：七尾線列車在津幡斷掉，特急能登かがり火（金沢發著、津幡不停）
看起來從羽咋出發；のと鉄道直通車也看不到穴水側。`convert_jrwest.py` 之後執行
`py data/Japan/JR_West/script/patch_ir_through.py [--fetch]`：用駅探的七尾線各站清單
（`json/raw_nanao_ekitan.json`）以「車次＋共同站時刻」配對，把 金沢–津幡 包成
`IRいしかわ鉄道`、和倉温泉–穴水 包成 `のと鉄道` 的 is_other 段。
只掃 IR 各站不夠：上行能登かがり火在 IR 區間只停終點金沢，不會出現在任何 IR 站的發車清單。

### 北陸支線的現行觀光列車（`patch_ir_through.py::append_tourist`）

`data_new.json` 是 2026 上半年的資料，花嫁のれん・べるもんた 等標 `valid_until: 2026-06-28` 後就不再顯示。
patch 腳本另從駅探（七尾線 `raw_nanao_ekitan.json`、城端・氷見線 `raw_johana_himi_ekitan.json`，`--fetch` 重爬）
取**非普通/能登かがり火**的班次，換成本系統站 id 與既有 type 標籤（`TOURIST_LABEL`），行駛日取自逐日掃描（`raw_*_dates.json`），以 irregular＋dates
加進兩個檔，標 `source: "ekitan"`（重跑先移除再加）。顏色在 setting.json 的「觀光」分組。
⚠️ 其餘地區的季節/觀光列車同樣停在上半年版本；整份 data_new.json 需要找到原爬蟲重抓才能全面更新。
