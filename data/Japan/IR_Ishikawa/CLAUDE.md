# CLAUDE.md — IRいしかわ鉄道

北陸新幹線延伸後由 JR 西日本 北陸本線移管的第三セクター。單線、單一 segment，
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/IR_Ishikawa/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/IR_Ishikawa/script/timetable.py          # 駅探 → raw_timetable.json（tools/ekitan.py，數分鐘）
py data/Japan/IR_Ishikawa/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/IR_Ishikawa/script/build_setting.py      # → setting.json（依實際種別配色）
py tools/validate_system.py data/Japan/IR_Ishikawa --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、運転日、特定日車兩檔互補）見 `data/Japan/JR_Central/CLAUDE.md`。

## 直通他社 (is_other)

`convert_timetable.py` 直接讀相鄰系統（ハピライン／IR／あいの風／JR西日本 的北陸支線段）的
topology.json 取站名決定歸屬，不必手寫站名清單；尚未收錄的えちごトキめき鉄道 以 `TOKIMEKI` 站名補上。
