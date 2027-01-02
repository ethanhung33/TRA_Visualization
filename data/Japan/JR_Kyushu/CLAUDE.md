# CLAUDE.md — 九州旅客鉄道 (JR 九州) 在來線

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`／**data_fetch_strategy**: `WEEKEND_FILE`（weekday / holiday）
- **view_type**: 全 `LINEAR`；24 個 preset（`build_setting.py::PRESETS`）
- 規模：25 segment、591 站；每天約 2,900–2,980 班
- 九州・西九州新幹線不在本系統

## 資料源：駅探 ekitan.com

端點與欄位見 `data/Japan/JR_Central/CLAUDE.md`，爬取與轉換都在 `tools/ekitan.py`。

```
py data/Japan/JR_Kyushu/script/build_topology.py     # 維基 → topology.json
py data/Japan/JR_Kyushu/script/timetable.py          # 駅探 → raw_timetable.json、raw_dates.json
py data/Japan/JR_Kyushu/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/JR_Kyushu/script/build_setting.py      # → setting.json（新種別會自動配色並列出）
py tools/validate_system.py data/Japan/JR_Kyushu --timetable-sample 0
```

爬取全程約 10 小時（約 1 萬頁＋逐日掃描 67 天 × 140 頁）。中斷後三天內重跑會接續（`*.partial.jsonl`）。
2026-12-23 以 0.25 秒間隔連抓約三千頁後被回 403，隔天解除；現為 2 秒，被擋會全體停等，持續被擋就中止。

## 特殊處理

- **站名**：爬蟲以駅探路線頁的站名為準，不依賴拓樸。山陽本線（7102）只取 下関。
- **肥薩線** 八代–人吉–吉松 因 2020 年水災停駛：只有 八代–葉木、一勝地–人吉 的「タクシー代行」，其餘站沒有車。
- **日田彦山線 BRT**（`hitahikosan_brt`，添田–日田 36 站）：種別「BRTひこぼし」。夜明・光岡・日田 與久大本線共用站 id。
- **長崎本線** 喜々津–浦上 有新線（`nagasaki_main`，經 現川）與舊線（`nagasaki_old`，經 長与）；
  站頁的「長与経由普通」視為普通。
- **筑肥線直通地下鐵**：他社段的「博多」改名「地下鉄博多」，避免與 JR 博多 混成同一站。
- **is_other**：福岡市地下鐵、肥薩おれんじ鉄道、南阿蘇鉄道（`OTHER_OPERATORS`）。
- **途中變更番号**（例：川内→国分 2425M→6926M 於 鹿児島中央）與 **併結**（みどり＋ハウステンボス 於 早岐）：
  `convert_system(link=True)` → `ekitan.link_trains()`，切點取自各站方向頁列出的番号（`labels`），
  寫成 `coupled_with` 的 direct／split／merge。
- **３６ぷらす３** 博多→鹿児島中央 只記 熊本 之後直達：`add_via()` 補通過站，讓它走肥薩おれんじ鉄道而非肥薩線。
- **かんぱち・いちろく、或る列車**：旅行商品，駅探沒有列 → 手寫在 `script/tourist_trains.json`（`tools/tourist_trains.py`）。
  時刻與行駛日取自官網繁中版 `chinese/train/kanroku.html`、`aruressha.html`（2026-08～2027-02），下一期公布後要手動補。
  官網擋 curl，用瀏覽器（Playwright）開得了；日曆的行駛日是 `schedule__calendar-day` 上的 `is-all`（いちろく是 `is-limited`）。
- **海幸山幸**：2026 年 12 月上旬起因車輛改裝長期停駛，所以沒有收錄；恢復後重爬即可。
- **行駛日**：逐日掃描（`raw_dates.json`），`ekitan.PUBLISHED_UNTIL` 之後只有定期列車。
- **示意路網圖**：`json/schematic_spec.json` 手寫版面。
