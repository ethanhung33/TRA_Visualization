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
py data/Japan/JR_Central/script/timetable.py          # 駅探 → raw_timetable.json（約 1 小時，4 workers）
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
- **去重**：同一班車會從多條線的站頁各被找到一次（tx 前綴依路線不同）→ 以 (番号, 首站, 首發) 去重。
- **撞號**：約 100 個番号跨區重複 → `番号|首站id`。
- **is_other**：JR東日本／JR西日本／伊勢鉄道（快速みえ 河原田–津）／愛知環状鉄道／
  小田急（ふじさん）／伊豆箱根（踊り子 修善寺）依 `OTHER_OPERATORS` 站名歸屬，未收錄者為「他社線」。
- 無 coupled_with（駅探無直通/併結欄位）。
- **運転日**：列車頁的「運転日」欄（臨時/季節車才有）由 `convert_timetable.py::classify_operation` 解析：
  - `…運転` → `operation:"irregular"` + `dates`（前端只在那幾天顯示）
  - `…運休` → `exclude_dates`
  - 支援 `11月2・20〜22日`、跨月/跨年範圍 `12月29日〜1月2日`、`2月27日までの金・土曜`、
    `…の毎日と2月6〜28日の土曜・休日` 等寫法；條件式展開到今天起 200 天，「休日」只以週日近似。
  - 駅探的平日/休日清單只列**近期**會開的班次，所以遠期臨時車抓不到；例：2026-11-22 爬到的
    岐阜–蘇原 臨時快速 97xxD（11月22日運転）。
- **示意路網圖**：`json/schematic_spec.json` 手寫版面（自動排版會把関西本線與東海道本線
  名古屋以南排成貼近的平行線）。金山是東海道／中央本線共用站，故兩線都從金山分岔。
