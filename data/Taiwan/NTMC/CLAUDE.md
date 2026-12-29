# CLAUDE.md — 新北捷運 (NTMC)

- **路線**：環狀線、三鶯線、淡海輕軌（綠山線、藍海線）、安坑輕軌。車種就是路線名
- **班表**：平日／假日各一份（`WEEKEND_FILE`），國定假日讀 `data/Taiwan/holidays.json`

## 更新

```
py data/Taiwan/NTMC/script/timetable.py              # 下載並轉換（需要 TDX_CLIENT_ID、TDX_CLIENT_SECRET）
py data/Taiwan/NTMC/script/timetable.py --offline    # 用 raw/ 重轉
py tools/pack_timetable.py Taiwan/NTMC
```

來源是 TDX `https://tdx.transportdata.tw/api/basic/v2/Rail/Metro/<資料集>/<代碼>`（政府資料開放授權）。
環狀線、三鶯線的代碼是 `NTMC`，兩條輕軌是 `NTRT`（`NTDLRT`、`NTALRT` 是同樣的內容分開放），原始檔為 `raw/raw_*.json`、`raw/raw_NTRT_*.json`。

## 特殊處理

- 沒有車次，由 `tools/tdx.py` 的 `chain` 把各站時刻串成列車；車次是自編的主鍵，畫面上不顯示。
- **環狀線的時刻有錯**：有幾站整欄照抄鄰站（平日往大坪林，中和與景安一分不差，實際要開 3 分多）。
  `tdx.consistent` 會剔除與前後站矛盾的站（🩹），改由前後站內插；比官方末班車還晚的時刻也剔除（✂️，`drop_after_last`）。
  TDX 修正後這些訊息會自己消失。
- TDX 的班距說明寫「板橋至新北產業園區約 23 分、中和至大坪林約 10 分」，但逐站時刻是全程車，兩者不一致；這裡依逐站時刻。
- 輕軌沒有站間行駛時間，由相鄰兩站的時刻差求得（`measured_runs`）。
- 三鶯線的里程在 TDX 都是 0，用直線距離 ×1.05 估算。
