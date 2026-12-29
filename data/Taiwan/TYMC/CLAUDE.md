# CLAUDE.md — 桃園機場捷運 (TYMC)

- **班表**：平日／假日各一份（`WEEKEND_FILE`），國定假日讀 `data/Taiwan/holidays.json`
- **路線**：單一 segment `airport`，A1 台北車站～A22 老街溪，22 站；車種是直達車、普通車
- **里程**：TDX `StationOfLine` 的 `CumulativeDistance`

## 更新

```
py data/Taiwan/TYMC/script/timetable.py              # 下載並轉換（需要 TDX_CLIENT_ID、TDX_CLIENT_SECRET）
py data/Taiwan/TYMC/script/timetable.py --offline    # 用 raw/ 重轉
py tools/pack_timetable.py Taiwan/TYMC
```

來源是 TDX `https://tdx.transportdata.tw/api/basic/v2/Rail/Metro/<資料集>/TYMC`（政府資料開放授權），
用到 `StationOfLine`、`Station`（座標）、`StationTimeTable`、`S2STravelTime`，原始檔存成 `raw/raw_<資料集>.json`。

## 特殊處理

- TDX 只有各站的時刻、沒有車次，由 `tools/tdx.py` 的 `chain` 串成列車。車次（C 普通、E 直達）是自編的主鍵，畫面上不顯示。
- 平日、假日的老街溪 5:33 首班車跳過興南～桃園體育園區、領航～大園，資料卻標成每站停；`chain` 會印「↪ 之後直達」把它接起來。
  出現「⚠️ 接不到下一站」才需要查。
- 終點站沒有到站時刻，用 `S2STravelTime` 推算。
- 換算檢查：成品的發車數應與原始資料的筆數相同（2026-12：平日 3752、假日 3650）。
