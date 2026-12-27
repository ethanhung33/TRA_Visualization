# CLAUDE.md — 近畿日本鐵道 (Kintetsu)

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`（月曆；年末年始讀休日檔，`data/Japan/holidays_yearend.json`）
- **view_type**: 全部為 `LINEAR`
- **時刻表策略**: `WEEKEND_FILE`

## 路線結構

日本最大私鐵，路線代碼如下（對應 `route_dict`）：

| 代碼 | segment id | 路線 |
|------|-----------|------|
| A | namba_nara | 難波線（大阪難波－布施） |
| B | kyoto_kashihara | 京都線・橿原線 |
| C | keihanna | けいはんな線 |
| E | nagoya | 名古屋線 |
| F | minamiosaka_yoshino | 南大阪線・吉野線 |
| M | yamada_toba_shima | 山田線・鳥羽線・志摩線 |

全路線皆有直通運轉（阪神、大阪 Metro 等），爬蟲限定在近鐵 topology 範圍內。

## 時刻表爬取

**腳本**: `script/timetable.py`

**資料來源**: `eki.kintetsu.co.jp`（**Shift-JIS 編碼**，需 `response.encoding = 'shift_jis'`）

**執行**:
```
py data/Japan/Kintetsu/script/timetable.py
```

**兩階段流程**:
1. 依 `slCode` 規律遍歷所有路線的 T5 頁面（清單寫在 `get_all_station_urls(d_val)` 內，`d_val=0` 為平日，`d_val=1` 為土休日）
2. 從 T5 取得 T7 連結（每班車一個 `tx` 參數），並行抓取詳細時刻

**並行**: 30 workers（`WORKERS = 30`）

**測試模式**: 設 `TEST_MODE = True` 可抽樣 150 班快速驗證

**輸出**:
- `json/timetable/timetable_weekday.json`
- `json/timetable/timetable_holiday.json`（`TEST_MODE=False` 時才生成）

## 特殊邏輯

### 車種正規化 (`clean_train_type`)

官網表頭把設備註記與車次號混在車種欄位裡，未處理的話 `type` 會對不上 `setting.json`
的 `train_color` key（實測平日 41 種、假日 55 種車種無色，共影響 300+ 班）：

```
特急ひのとり7列車（車いす対応車両）              → 特急ひのとり
観光特急しまかぜ（京都発着）（車いす対応車両・車内販売） → 観光特急しまかぜ
```

規則：移除含「車いす」「車内販売」「発着」的全形括號段落，以及 `\d+列車`。
正規化後車種收斂為 15 種，與 `train_color` 完全對應。

### 站名對應 (`STATION_MAPPING`)

近鐵與其他業者共用站名不同，如「難波」→「大阪難波」、「奈良」→「近鉄奈良」。需在 `STATION_MAPPING` 維護對應表，若爬到未知站名且不在 `EXTERNAL_NETWORKS` 黑名單中，腳本會印出警告。

### 直通運轉過濾 (`EXTERNAL_NETWORKS`)

阪神電鐵、京都市營地下鐵、大阪 Metro 中央線等外部路網車站列入黑名單，只保留近鐵境內停靠紀錄。若某班車在近鐵境內停靠不到 2 站則直接丟棄。

### 從他社開進來的車 (`add_inbound`)

原始資料只有「從近鐵開往他社」的停站，開進來的車從邊界站才開始。補法：
- 阪神：讀本專案的 `Hanshin` 班表，以它記的近鐵區間停靠時刻配對；Hanshin 重爬後要重跑這裡的 `convert_timetable.py`。
- 大阪 Metro 中央線、京都地下鐵烏丸線：`script/subway.py` 抓駅探站頁存成 `json/raw_subway.json`（改點時重抓）。
  邊界站的發車歸在近鐵線，所以終點要指定為前一站（高井田、くいな橋）。
  中央線連到 `Osaka_Metro`，它的直通區間取自這裡的成品班表，所以近鐵重轉後要重跑 `Osaka_Metro` 的 `convert_timetable.py`。

### Segment 切分

透過「相鄰兩站共同路線集合的交集」逐站推進，交集為空時即切開為新 segment。切分後同樣以子集合去重邏輯移除重疊段。

### 物理指紋去重

同一班車可能在不同路線頁面出現多次，使用 `signature = f"{day}_{type}_{起站}_{發車時間}_{末站}_{到達時間}"` 確保每班車只輸出一次。

### 觀光特急的運行日 (`sightseeing_days.py`)

しまかぜ・あをによし・青の交響曲 的運行日官方只以月曆圖片公布，且不完全照「每週停一天」，所以逐格讀圖片底色，
存成 `json/sightseeing_days.json`，由 `convert_timetable.py` 寫成 `dates`。**超出已公布月份（目前到 2027-05-31）就不顯示**，
要定期重跑 `sightseeing_days.py` 與 `convert_timetable.py`。
- 青の交響曲 停駛日由一般特急車輛以同一時刻行駛（近鐵 2016-02-17 發表資料）→ 另加一班「特急」。
- 賞櫻期（2027-04-01～04-11）青の交響曲 走臨時ダイヤ，時刻未收錄；這幾天原時段也以「特急」顯示（推定）。
