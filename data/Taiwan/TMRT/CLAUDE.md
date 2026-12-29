# CLAUDE.md — 臺中捷運 (TMRT)

- **班次全部是預估的**：官網寫明「列車時刻依運行狀況由系統自動調整，故無提供時刻表」，TDX 的 `StationTimeTable` 也不支援。
  依首末班車與班距排出整天的車，車種叫「綠線（預估）」，給轉乘查詢與等時圈搭
- 首頁不列按鈕（`data/global.json` 的 `network_only`），只出現在全臺路網圖與查詢；
  在路網圖點車站再點「綠線」仍可看預估的運行圖（沒有 `view_presets`，前端自動用整條線）

## 更新

```
py data/Taiwan/TMRT/script/timetable.py              # 下載並轉換（需要 TDX_CLIENT_ID、TDX_CLIENT_SECRET）
py data/Taiwan/TMRT/script/timetable.py --offline    # 用 raw/ 重轉
py tools/pack_timetable.py Taiwan/TMRT
```

來源是 TDX `https://tdx.transportdata.tw/api/basic/v2/Rail/Metro/<資料集>/TMRT`（政府資料開放授權），原始檔為 `raw/raw_<資料集>.json`。

## 預估的依據

- 行駛與停車時間：`S2STravelTime`，精確到秒。
- 首末班車：`FirstLastTimetable`，與官網 `https://www.tmrt.com.tw/metro-life/first-last-train` 相同。
  首班車同時從好幾站開出（四維國小、市政府、大慶等都是 06:00）；末班車各站照公布的時刻。
- 班距：`Frequency`（2024 年 4 月）平日尖峰 6 分、離峰 9 分，假日 8～10 分，23 時後 20 分。
  官網只寫範圍（尖峰 5～8、離峰 8～10、深夜 10～20 分），2026-12-29 晚上首頁顯示「目前班距 9 分鐘」，相符。
- 2026 年 4 月起平日 17:20～17:50 北上加密為 4 分 45 秒，TDX 沒有，寫在 `BOOSTS`。
- 時段以起站的發車時刻為準。跨年等活動的加班與延長營運不含在內。
