# CLAUDE.md — えちぜん鉄道

北陸の地方私鉄。`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar`），全 `LINEAR`。
也是組合系統 `data/Japan/Hokuriku/`（北陸 全線）的成員。

## 執行

```
py data/Japan/Echizen/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Echizen/script/timetable.py          # 駅探 → raw_timetable.json（tools/ekitan.py）
py data/Japan/Echizen/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Echizen/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/Echizen --timetable-sample 0
```

資料源與轉換規則見 `data/Japan/JR_Central/CLAUDE.md`；直通他社的 is_other 歸屬讀相鄰北陸系統的 topology.json。
同一班車會從多條線的站頁以不同 tx 被找到，去重後班次明顯少於 raw 屬正常。

## 備註

- 仁愛グランド前 為臨時駅（イベント時のみ），駅探無停靠 → 拓樸排除。
- えちぜん「福井」與 JR 福井不同站，組合系統不對應；田原町 與福井鉄道共用並直通。
