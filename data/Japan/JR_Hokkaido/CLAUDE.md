# CLAUDE.md — 北海道旅客鉄道 (JR 北海道) 在來線

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`／**data_fetch_strategy**: `WEEKEND_FILE`（weekday / holiday）
- **view_type**: 全 `LINEAR`；17 個 preset（`build_setting.py::PRESETS`）
- 規模：16 segment、310 站；每天約 1,150 班
- 北海道新幹線不在本系統（見 `Tohoku_Hokkaido_Joetsu_Hokuriku_Shinkansen`）

## 資料源：駅探 ekitan.com

端點與欄位見 `data/Japan/JR_Central/CLAUDE.md`，爬取與轉換都在 `tools/ekitan.py`。

```
py data/Japan/JR_Hokkaido/script/build_topology.py     # 維基 → topology.json
py data/Japan/JR_Hokkaido/script/timetable.py          # 駅探 → raw_timetable.json、raw_dates.json（約 90 分鐘，可接續）
py data/Japan/JR_Hokkaido/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/JR_Hokkaido/script/build_setting.py      # → setting.json（新種別會自動配色並列出）
py tools/validate_system.py data/Japan/JR_Hokkaido --timetable-sample 0
```

## 特殊處理

- **已廢止、不收錄**：留萌本線、根室本線 富良野–新得、日高本線 鵡川以南、石勝線夕張支線。
- **拓樸排除的站**（`SKIP`）：陣屋町、北旭川（貨物站）、Fビレッジ（預定 2028 年開業）。
- **函館本線** 大沼–森 有兩條路：`hakodate` 走大沼公園，`hakodate_sawara` 走渡島砂原（砂原支線）。
- **藤城支線**（`fujishiro`，七飯–大沼，下行專用、中間無站）：不停新函館北斗的下行普通車（823D、825D、5887D）走這條，
  由 `convert_timetable.py` 的 `via_fujishiro` 從本線切出來；維基車站表沒有這段，寫在 `build_topology.py`。
  標了 `separate_track`，本線與支線的視圖才不會互相混入對方的車（在七飯、大沼斷開）。
- **季節性停靠站**：ラベンダー畑、原生花園、細岡 冬季沒有列車，驗證器的 coverage 警告屬正常。
- **種別**：駅探只給愛稱，特急與快速由 `convert_timetable.py` 的 `LIMITED`／`RAPID` 分類；
  沒列到的愛稱轉換時會印警告。大雪 自 2025-03-15 起是特別快速，不是特急。
- **道南いさりび鉄道**：列車駛入 函館–五稜郭，七重浜以遠標為 is_other。
- **示意路網圖**：`json/schematic_spec.json` 手寫版面。
- **冬季觀光列車**：赤い星、流氷物語、ＳＬ冬の湿原号 只在特定日行駛；資料沒寫種別，保留原名，車種篩選自成「観光列車」一組。
  駅探只列到 2 月底，3 月以後的行駛日與 2027 年春夏的 赤い星（釧路～知床斜里）、特急薫風の丘、青い星 手寫在 `script/tourist_trains.json`。
- **已停駛的ノロッコ号**：くしろ湿原ノロッコ号（最後 2026-10-10）、富良野・美瑛ノロッコ号（最後 2026-09-23）保留 2026 年最後一季，
  時刻與行駛日取自 JR 北海道新聞稿（網址在各筆 `source`），同樣手寫在 `script/tourist_trains.json`。官方多半只公布發車時刻。
  開在那些日期時，其他列車是現行班表，不是 2026 年夏天的。
- **時刻改正**：逐日掃描到 `ekitan.PUBLISHED_UNTIL`（2027-02-28）；2027-03-13 改正後要重爬。
