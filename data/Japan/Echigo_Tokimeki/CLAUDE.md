# CLAUDE.md — えちごトキめき鉄道（越後心動鐵道）

北陸新幹線延伸到金沢時移管的第三セクター，兩個 segment 都以 直江津 為終點：
`hisui_line` 日本海ひすいライン（市振–直江津，原北陸本線）、`haneuma_line` 妙高はねうまライン（妙高高原–直江津，原信越本線）。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/Echigo_Tokimeki/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Echigo_Tokimeki/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，每頁 2 秒，約 20 分鐘）
py data/Japan/Echigo_Tokimeki/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Echigo_Tokimeki/script/build_setting.py      # → setting.json（依實際種別配色）
py tools/validate_system.py data/Japan/Echigo_Tokimeki --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **直通他社 (is_other)**：あいの風とやま（泊 方面）、JR 東日本（特急しらゆき、信越本線），站名由 `ekitan.neighbor_stations()` 讀對方拓樸；
  尚未收錄的ほくほく線以 `HOKUHOKU` 站名列出。
- ひすいライン→はねうまライン 直通車在 直江津 換番号（1631D→2326D），以 `coupled_with` 相接。
- 觀光列車「雪月花」駅探沒有列，依官網手寫在 `script/tourist_trains.json`（`tools/tourist_trains.py`），到 2027-06-27。途中折返，切成數段以 `coupled_with` 相接。
  2027-03-13 改正後要核對午前便、午後便時刻。沒有收錄：雪国コース（1/30、2/8、2/12）、觀櫻會期間午後便延伸到高田。
- あいの風、IR、ハピライン、JR 東日本的轉換腳本會讀這裡的拓樸；改站名後它們也要重轉。
