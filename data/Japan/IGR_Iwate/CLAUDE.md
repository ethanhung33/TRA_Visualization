# CLAUDE.md — IGRいわて銀河鉄道（IGR岩手銀河鐵道）

東北新幹線延伸到八戸時由 JR 東日本 東北本線移管的第三セクター，單一 segment 盛岡–目時 82.0 km。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/IGR_Iwate/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/IGR_Iwate/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，每頁 2 秒，約 15 分鐘）
py data/Japan/IGR_Iwate/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/IGR_Iwate/script/build_setting.py      # → setting.json（依實際種別配色）
py tools/validate_system.py data/Japan/IGR_Iwate --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **小繋**：維基寫「小繫」、駅探寫「小繋」，由 `tools/jp_station_name.py` 的 `KANJI_VARIANTS` 統一。
- **直通他社 (is_other)**：青い森鉄道（目時 以北，到 八戸）、JR 東日本花輪線（好摩 以北）與東北本線（盛岡 以南）。
  花輪線的車跑 盛岡–好摩，也畫在本系統的運行圖上。站名都讀對方的拓樸。
- **青山** 與 JR 越後線的青山（新潟）同名不同站；JR_East 以 `AMBIGUOUS` 區分。
- 全部是普通車，沒有快速。
- 青い森鉄道、JR 東日本的轉換腳本會讀這裡的拓樸；改站名後它們也要重轉。
