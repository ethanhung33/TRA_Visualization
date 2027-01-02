# CLAUDE.md — 北越急行

單一 segment `hokuhoku_line` ほくほく線 六日町–犀潟 59.5 km，全線單線；兩端直通 JR 東日本：上越線到 越後湯沢、信越本線到 直江津。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。2023 年 3 月起沒有快速，平常全是普通車。

## 執行

```
py data/Japan/Hokuetsu/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py；排除直通區間的 黒井、直江津）
py data/Japan/Hokuetsu/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，路線 42600，約 7 分鐘）
py data/Japan/Hokuetsu/script/convert_timetable.py  # → timetable_weekday/holiday.json，最後加上手寫的特急
py data/Japan/Hokuetsu/script/build_setting.py      # → setting.json（特急與 JR_East 同色，所以要先有 JR_East 的 setting.json）
py tools/validate_system.py data/Japan/Hokuetsu --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **直通 JR 東日本 (is_other)**：站名讀 `JR_East` 的拓樸；`JR_East` 的轉換腳本則在 `OTHER_OPERATORS` 手寫了本線站名，`Echigo_Tokimeki` 讀這裡的拓樸。改站名時三邊都要重轉。
- **假日延長運轉**：836M、837M、840M、841M、842M 在假日延長到 直江津／越後湯沢，駅探列成另一筆（tx 不同、番号相同）。
  JR 官網把延長段拆成 8836M、8837M、8839M～8842M，`JR_East` 的 `join_extensions()` 會接回原車次，兩家合併時才不會畫兩次。
- **特急 ほくほく十日町雪まつり**（2027-02-20，新宿–十日町）：駅探的本線頁面沒有列，依 JR 東日本官網手寫在 `script/tourist_trains.json`。
  越後湯沢 換番号（9005M→9028M、9025M→9006M）；六日町 通過，時刻依里程推算，與 `JR_East` 的 `via_muikamachi()` 相同，要一起改。
- 臨時普通車（98xxM）在年末年始與十日町雪まつり當天行駛，駅探有列；同番号在不同日子時刻不同。年末年始的時刻已與官方 PDF 核對：
  https://www.hokuhoku.co.jp/pdf/nenmatsunenshi2027.pdf
- **因雪停駛**不會反映在班表上（例：2027-01-02 全天、01-03 到中午，上越線 水上–長岡 停駛，本線只開 六日町–直江津）。
- **2027-03-13 改正**後要重爬：829M 在 くびき 提早 2 分發車（六日町 9:17 到），826M 犀潟、841M 直江津–犀潟 也有小改。
  https://www.hokuhoku.co.jp/press/20261211.pdf
- 沒有標示「ゆめぞら」（車廂天花板放映影片）：只在星期日，3/12 以前是 830M、835M、836M、841M，改正後是 831M、832M、837M、840M。
