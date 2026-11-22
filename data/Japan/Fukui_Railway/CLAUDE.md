# CLAUDE.md — 福井鉄道

北陸の地方私鉄。`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar`），全 `LINEAR`。
也是組合系統 `data/Japan/Hokuriku/`（北陸 全線）的成員。

## 執行

```
py data/Japan/Fukui_Railway/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Fukui_Railway/script/timetable.py          # 駅探 → raw_timetable.json（tools/ekitan.py）
py data/Japan/Fukui_Railway/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Fukui_Railway/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/Fukui_Railway --timetable-sample 0
```

資料源與轉換規則見 `data/Japan/JR_Central/CLAUDE.md`；直通他社的 is_other 歸屬讀相鄰北陸系統的 topology.json。
同一班車會從多條線的站頁以不同 tx 被找到，去重後班次明顯少於 raw 屬正常。

## 備註

- 路面區間的維基站名帶「停留場」後綴、表中有「鉄軌分界点」→ `wiki_topology.py` 去除/排除。
- 大多數電車開往福井駅（福井城址大名町–福井 支線，`fukubu_ekimae`）；田原町 起與えちぜん鉄道三国芦原線直通。
- 福井鉄道「福井」與 JR／ハピライン 福井 是不同月台，組合系統不對應（福武線不接ハピライン）。
