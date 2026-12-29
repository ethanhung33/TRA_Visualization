# CLAUDE.md — 臺北捷運 (TRTC)

- **班表**：平日／假日各一份（`WEEKEND_FILE`），國定假日讀 `data/Taiwan/holidays.json`。
  紅線與新北投支線的週六、週日不同，都放在假日檔，以 `day_kind` 區分（國定假日同週日）
- **路線**：淡水信義、松山新店、中和新蘆（迴龍、蘆洲）、板南，加新北投、小碧潭支線。車種就是路線名
- **文湖線是預估的**：機動發車、沒有時刻表（TDX 的 `StationTimeTable` 是 0 筆），所以依班距排出預估的車，
  車種叫「文湖線（預估）」，讓轉乘查詢與等時圈能搭；不提供運行圖視圖（從路網圖選線仍畫得出來）

## 更新

```
py data/Taiwan/TRTC/script/timetable.py              # 下載並轉換（需要 TDX_CLIENT_ID、TDX_CLIENT_SECRET）
py data/Taiwan/TRTC/script/timetable.py --offline    # 用 raw/ 重轉
py tools/pack_timetable.py Taiwan/TRTC
```

來源是 TDX `https://tdx.transportdata.tw/api/basic/v2/Rail/Metro/<資料集>/TRTC`（政府資料開放授權），
用到 `StationOfLine`、`Station`（座標）、`StationTimeTable`、`S2STravelTime`、`FirstLastTimetable`、`Frequency`，原始檔存成 `raw/raw_<資料集>.json`。

## 特殊處理

- 沒有車次，由 `tools/tdx.py` 的 `chain` 把各站發車時刻串成列車；車次是自編的主鍵，畫面上不顯示。
  轉換結尾會核對「原始發車筆數＝串進列車的筆數」，出現 ❌ 或「接不到下一站」才需要查。
- 只有發車時刻，到站時刻＝前站發車＋`S2STravelTime` 的行駛時間。那份是 2020 年的，沒有廣慈／奉天宮，
  該區間寫在 `NEW_RUNS`（由相鄰兩站的發車差推得）。
- 轉乘站（台北車站 R10／BL12 等）合併成同一個 id，用 `SEGMENTS` 裡先出現的站碼；新增路線要加在最後，既有的 id 才不會變。
- TDX 的累計里程中，廣慈／奉天宮到象山只有 0.1 km，改用直線距離估算（1.42 km）。
- 各視圖都要 `strict_segments`，否則轉乘站會畫進別條線的車。

- `json/schematic_spec.json` 是手寫的示意圖版面（加入文湖線後，自動排版的約束無解）。

## 文湖線的預估（`tools/tdx.py` 的 `estimate()`，與臺中捷運共用）

- 行駛時間：`S2STravelTime`。首班、末班：`FirstLastTimetable` 各站公布的時刻（末班車會在大安多等約 18 分）。
- 班距：`Frequency` 只有範圍（尖峰 2～4 分、離峰 4～10 分、23 時後 12 分），取尖峰 3、離峰 5，寫在 `HEADWAY`。
  離峰的 5 分是參考 2026-12-29（二）21 時的實測 3.7～4.5 分，其他時段、假日沒有量過。
- 想要實際班次：`LiveBoard/TRTC` 有文湖線各站「下一班還有幾分鐘」，約每分鐘更新，整天記錄可還原當天的運行；
  `LivePosition` 只支援高雄輕軌。
