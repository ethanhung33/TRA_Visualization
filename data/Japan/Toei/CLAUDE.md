# CLAUDE.md — 都営交通 (Toei)

## 基本資訊
- **system_id**: `Toei`
- **calendar_type**: `WEEKDAY_BITMAP` / **data_fetch_strategy**: `WEEKEND_FILE`（假日曆 `holidays_yearend.json`）
- **timezone_offset**: 9（JST）

## 資料來源與授權

公共交通オープンデータセンター（ODPT）的公開 API `https://api-public.odpt.org/api/v4/`，不需金鑰。
授權 **CC BY 4.0**（東京都交通局・公共交通オープンデータ協議会），可公開轉載，但必須註明出處；
出處寫在 `index.html` 的資料來源清單，不可刪。里程取自日文維基百科各線的駅一覧。

一次查詢最多回 1000 筆，`timetable.py` 依「路線 × 運行日曆 × 方向」分開查，回滿 1000 筆即中止。

**都電荒川線的資料是 2021-02-22 改正版**（ODPT 之後沒有更新）。官網時刻表頁也標示同一改正日，應仍適用，
但沒有逐班核對過。官網有防爬機制，不要用程式抓。

## 路線結構（7 segment）

| segment | 路線 | 區間 |
|---------|------|------|
| `asakusa` | 浅草線 | 西馬込–押上 |
| `mita` | 三田線 | 目黒–西高島平 |
| `shinjuku` | 新宿線 | 新宿–本八幡 |
| `oedo_east` | 大江戸線 | 都庁前→飯田橋→清澄白河 |
| `oedo_main` | 大江戸線 | 清澄白河→六本木→新宿→都庁前→光が丘 |
| `arakawa` | 都電荒川線 | 三ノ輪橋–早稲田 |
| `nippori_toneri` | 日暮里・舎人ライナー | 日暮里–見沼代親水公園 |

- 站 id 為 `TOE_<站編號>`，同名站共用一個 id。
- 大江戸線是「6」字形，列車會經過都庁前兩次。切成兩段後，一段的尾就是下一段的頭；
  `main.js` 的 `getProcessedSegments` 遇到這種已經首尾相接的段就不翻轉。
- 都電站名保留官方寫法（王子駅前、大塚駅前），不去掉「駅前」。
- 異名轉乘（馬喰横山↔東日本橋↔JR 馬喰町、大門↔浜松町 等）寫在 `setting.json` 的 `map_transfers`
  與 `data/Japan/network_spec.json` 的 `extra_transfers`。

## 列車
- **直通車只畫到邊界站**（泉岳寺、押上、目黒、新宿）：ODPT 只提供都営區間的時刻，
  對方公司（京急、京成、北総、東急、相鉄、京王）也還沒收錄。日後新增那些系統時才能接起來。
- 不同路線會用相同車次（973K 同時在浅草線與新宿線）→ 重複者加 `|線名` 後綴，畫面只顯示 `|` 之前。
- 都電的番號是 ODPT 自編，不是真的車次 → `no` 以 `|` 開頭，畫面不顯示。
- **`day_kind`**：都電的週六與假日班表不同，兩者都放在 `timetable_holiday.json`，以 `saturday`／`holiday` 標記，
  由 `core.js` 的 `dayFilter` 篩選。落在週六的國定假日與年末年始算 `holiday`。
- 3:00 以前的時刻算前一天深夜（+1440）。

## 執行
```
py data/Japan/Toei/script/timetable.py          # 下載原始資料
py data/Japan/Toei/script/build_topology.py     # 重建拓樸（改站時才需要）
py data/Japan/Toei/script/convert_timetable.py
py tools/validate_system.py data/Japan/Toei --timetable-sample 0
```
