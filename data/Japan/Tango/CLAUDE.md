# CLAUDE.md — 京都丹後鉄道 (Tango / KTR)

## 基本資訊
- **calendar_type**: `WEEKDAY_BITMAP`（平日 / 土休日兩檔）
- **view_type**: `LINEAR`
- **時刻表策略**: `WEEKEND_FILE`
- 第三部門鐵道（WILLER TRAINS 營運），京都/兵庫北部。

## 路線結構（3 segment，宮津為 hub 交會）
| segment | 路線 | 區間 | id |
|---------|------|------|----|
| `miyamai_line` | 宮舞線 | 西舞鶴→宮津（7 站） | MM01–MM06, MZ |
| `miyatoyo_line` | 宮豊線 | 宮津→豊岡（13 站） | MZ, MT01–MT12 |
| `miyafuku_line` | 宮福線 | 宮津→福知山（14 站） | MZ, MF01–MF13 |

**交會站**：宮津（`MZ`，三線共用同一 id、各段各自 km）。宮豊線 km 由宮津線(西舞鶴起)減 24.7 換算為宮津起點。
福知山 / 西舞鶴 / 豊岡 為與 JR 的轉乘端點，亦屬 KTR 站。

## JR西日本 特急直通（はしだて 等）— 智頭急行式處理
JR西の特急（はしだて・たんごリレー等）由京都經山陰本線、福知山直通至天橋立/豊岡。
- **抓取**：這些直通車在駅探的 KTR 路線頁就有，故掃 KTR 三線就涵蓋，不需另掃 JR 線。
- **轉換**：其 JR 段（京都-綾部，山陰本線）的站不在 KTR 拓樸 → `convert_timetable.py` 自動略過，只留 KTR 段（福知山→大江→宮津→天橋立/豊岡），並在宮津交會站切成 宮福線＋宮豊線 兩段。此即「智頭急行」式作法（外運營商路段不入拓樸、前端/轉換自然略過）。

## 資料來源與爬取

- **里程**：維基百科「京都丹後鉄道宮津線」（西舞鶴-豊岡）+「京都丹後鉄道宮福線」（宮津-福知山）。`build_topology.py` 內嵌。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：42800 宮舞・宮豊線、42900 宮福線。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。
- 種別欄は愛称（はしだて等）→ `convert_timetable.py` の `TYPES` で「特急はしだて」等に変換。

**執行**:
```
py data/Japan/Tango/script/timetable.py
py data/Japan/Tango/script/convert_timetable.py
py tools/validate_system.py data/Japan/Tango --timetable-sample 0
```

## 注意事項
- 車種：普通 / 快速 / 快速大江山 / 丹後あかまつ / 特急はしだて・こうのとり・たんごリレー。

## 運転日

`convert_timetable.py::apply_run_days` 以 `tools/opday.py` 解析駅探的「運転日」（丹後あかまつ、部分はしだて・こうのとり），
決定放進平日／休日哪個檔與行駛日。重爬後要更新 `DATA_MONTH`（用來推年份）。
`calendar_type` 必須是 `WEEKDAY_BITMAP`：平日／土休日按鈕模式沒有日期，前端不會套用行駛日。
