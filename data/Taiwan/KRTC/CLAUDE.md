# CLAUDE.md — 高雄捷運 (KRTC)

- **路線**：紅線、橘線、環狀輕軌。車種就是路線名
- **班表**：平日檔、假日檔（`WEEKEND_FILE`），國定假日讀 `data/Taiwan/holidays.json`。
  紅線、橘線分四種：週一～四、週五、週六與國定假日、週日，以 `service_days` 區分；輕軌只分平日、假日

## 更新

```
py data/Taiwan/KRTC/script/timetable.py              # 下載並轉換（需要 TDX_CLIENT_ID、TDX_CLIENT_SECRET）
py data/Taiwan/KRTC/script/timetable.py --offline    # 用 raw/ 重轉
py tools/pack_timetable.py Taiwan/KRTC
```

來源是 TDX `https://tdx.transportdata.tw/api/basic/v2/Rail/Metro/<資料集>/<代碼>`（政府資料開放授權），
紅線、橘線的代碼是 `KRTC`，輕軌是 `KLRT`，原始檔為 `raw/raw_*.json`、`raw/raw_KLRT_*.json`。

## 特殊處理

- 沒有車次，由 `tools/tdx.py` 串成列車；車次是自編的主鍵，畫面上不顯示。
- 「假日前一天」TDX 標的只有星期五，國定假日的前一天（不是星期五時）仍照一般平日。
- 站間行駛時間由相鄰兩站的時刻差取平均（`S2STravelTime` 只精確到分，而且高估），停車一律算 25 秒。
- 輕軌繞一圈回到籬仔內：轉換時終點那次的站碼是 `C1*`，寫檔後與 `C1` 同一站；視圖是 `CIRCULAR`。
- 哈瑪星（O1／C14）、美麗島（O5／R10）合併成同一站；凱旋↔前鎮之星、凹子底↔愛河之心異名，用 `map_transfers` 相連。
