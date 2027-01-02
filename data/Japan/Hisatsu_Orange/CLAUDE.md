# CLAUDE.md — 肥薩おれんじ鉄道（肥薩橙鐵道）

九州新幹線 新八代–鹿児島中央 開業時由 JR 九州 鹿児島本線移管的第三セクター，單一 segment 八代–川内 116.9 km。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/Hisatsu_Orange/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Hisatsu_Orange/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，每頁 2 秒，約 15 分鐘）
py data/Japan/Hisatsu_Orange/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Hisatsu_Orange/script/build_setting.py      # → setting.json（依實際種別配色）
py tools/validate_system.py data/Japan/Hisatsu_Orange --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **直通他社 (is_other)**：JR 九州 鹿児島本線，北到 新八代、南到 隈之城。站名讀 `JR_Kyushu` 的拓樸。
- 觀光列車「おれんじ食堂」駅探沒有列，手寫在 `script/tourist_trains.json`（`tools/tourist_trains.py`）。平常停駛，
  目前只有 2026-11-21～2027-01-30 的 10 天特別運行（新日期看官網 Web 予約 各方案的空位日曆，未滿 10 人會停駛）；官方只公布起訖時刻，途中停車站畫成通過。公布新日期後補上。
- 駅探只有普通車。沒有收錄的列車：
  - JR 九州「３６ぷらす３」：在本線不停站，駅探的站頁上沒有；`JR_Kyushu` 有這班車，經過本線的時刻是依里程推估的，所以不畫進來。
- `JR_Kyushu/script/convert_timetable.py` 的 `OTHER_OPERATORS` 手寫了本線站名；改站名時要一起改並重轉。
