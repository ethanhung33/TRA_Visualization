# CLAUDE.md — 青い森鉄道（青森鐵道）

東北新幹線延伸時由 JR 東日本 東北本線移管的第三セクター，單一 segment 目時–青森 121.9 km。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/Aoimori/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Aoimori/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，每頁 2 秒，約 20 分鐘）
py data/Japan/Aoimori/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Aoimori/script/build_setting.py      # → setting.json（依實際種別配色）
py tools/validate_system.py data/Japan/Aoimori --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **種別**：駅探對 しもきた、ふるさと大湊 只寫愛稱，共用工具會當成特急；JR 官方時刻表的種別是快速，由 `convert_timetable.py::label` 改成「快速しもきた」，與 JR_East 的寫法相同。
- **直通他社 (is_other)**：大湊線（野辺地 以北，JR 東日本）；尚未收錄的 IGRいわて銀河鉄道（目時 以南）以 `IGR` 站名列出。
- JR 東日本的轉換腳本會讀這裡的拓樸；改站名後要重轉。
