# CLAUDE.md — 東海旅客鉄道 (JR Central) 在來線

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`／**data_fetch_strategy**: `WEEKEND_FILE`（weekday / holiday）
- **view_type**: 全 `LINEAR`；12 個 preset（`build_setting.py::PRESETS`）
- 東海道新幹線不在本系統（見 `Tokkaido_Sanyo_Kyushu_Shinkansen`）
- 規模：15 segment、403 站；平日約 2,200 班、休日約 2,130 班

## 資料源：駅探 ekitan.com

JR 東海沒有官方逐車時刻表站；navitime 的 stops 頁沒有列車番号（且 2026-11 時整站 403）。
駅探的列車頁 URL 參數 `tx` 尾端即**真正的列車番号**（`500200-1101700-3121F` → `3121F`），
平日/休日以 `?dw=0` / `?dw=2` 指定（`dt=` 為具體日期）。

| 階段 | 端點 |
|------|------|
| 路線→站/方向 | `/timetable/railway/line/{lineId}`（站 a 後接該站各方向 `line-station/{x-y}/dN`） |
| 方向→列車 | `/timetable/railway/line-station/{x-y}/dN?dw=0` |
| 列車 | `/timetable/railway/train?...&tx=...&dw=0`：表頭 `.ek-onetrain-title-inner`（路線・始発／`種別　行先行き`），`td.td-station-name` + `td.td-dep-and-arr-time` |

列車頁列出**全程**（含他社直通區間，如 伊勢鉄道、JR東日本 篠ノ井線）。
特急的種別欄只寫愛称（`しなの`）→ 轉換時補成 `特急しなの`；`みえ` 是快速 → `快速みえ`。

## 執行

```
py data/Japan/JR_Central/script/build_topology.py     # 維基 → topology.json
py data/Japan/JR_Central/script/timetable.py          # 駅探 → raw_timetable.json（以前 0.6 秒間隔約 1 小時，現為 2 秒，約 3 倍時間）
py data/Japan/JR_Central/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/JR_Central/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/JR_Central --timetable-sample 0
```

## 特殊處理

- **拓樸**：沿用 JR_East 的 `build_topology.py`/`wikitable.py`/`station_name.py`。
  中央本線 名古屋–中津川 在「中央線 (名古屋地区)」條目、中津川–塩尻 在「中央本線」條目
  （累計キロ為「名古屋から」遞減 → 自動反轉）；関西本線 在「関西線 (名古屋地区)」。
  美濃赤坂支線無表 → `MANUAL_SEGMENTS`。西浜松（貨物駅）以 `SKIP_STATIONS` 排除。
- **異體字**：維基用「飛驒」、駅探用「飛騨」→ `KANJI_VARIANTS` 加 `驒→騨`。
- **ふじさん**：駅探在小田急站頁另有一個番号（`0402M`＝`2M`，tx 開頭 10102）→ `configure(skip_tx=…)` 略過。
- **去重**：同一班車會從多條線的站頁各被找到一次（tx 前綴依路線不同）→ 以 (番号, 首站, 首發) 去重。
- **撞號**：約 100 個番号跨區重複 → `番号|首站id`。
- **is_other**：JR東日本／JR西日本／伊勢鉄道（快速みえ 河原田–津）／愛知環状鉄道／
  小田急（ふじさん）／伊豆箱根（踊り子 修善寺）依 `OTHER_OPERATORS` 站名歸屬，未收錄者為「他社線」。
- 無 coupled_with（駅探無直通/併結欄位）。
- **行駛日（逐日掃描）**：`?dw=0/2` 只列**某一個代表日**，其他日子的臨時車完全不會出現。
  `timetable.py` 抓完平日/休日頁後會接著跑 `ekitan.scan_dates()`：用 `?dt=YYYYMMDD` 逐日掃描能涵蓋
  所有列車的最少方向頁（今天〜`ekitan.PUBLISHED_UNTIL`），存成 `json/raw_dates.json`
  （`run` = 每個 tx 的行駛日位元串、`extra` = 補抓到的臨時車）。只想更新行駛日用 `--dates-only`。
  - 轉換時 `ekitan.dated_days()` 依平日/休日（含國定假日）分兩檔：全開→不標；過半→`exclude_dates`；
    其餘→`operation:"irregular"`＋`dates`。年末年始改開休日班表的平日也因此正確。
  - `PUBLISHED_UNTIL` 之後的日期只有定期列車；JR 公布下一季臨時車後更新該常數並重跑。
  - 列車頁的「運転日」文字（`classify_operation`）只在沒有 `raw_dates.json` 時使用。
- **示意路網圖**：`json/schematic_spec.json` 手寫版面（自動排版會把関西本線與東海道本線
  名古屋以南排成貼近的平行線）。金山是東海道／中央本線共用站，故兩線都從金山分岔。
