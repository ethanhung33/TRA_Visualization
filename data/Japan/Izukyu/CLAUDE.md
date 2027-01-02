# CLAUDE.md — 伊豆急行

單一 segment `izukyu_line` 伊東–伊豆急下田 45.7 km，全線單線；伊東 起直通 JR 東日本 伊東線（普通到 熱海，特急到 東京、新宿）。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/Izukyu/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Izukyu/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，路線 16300，每頁 2 秒）
py data/Japan/Izukyu/script/convert_timetable.py  # → timetable_weekday/holiday.json，最後加上手寫的 THE ROYAL EXPRESS
py data/Japan/Izukyu/script/build_setting.py      # → setting.json（特急與 JR_East 同色，所以要先有 JR_East 的 setting.json）
py tools/validate_system.py data/Japan/Izukyu --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **直通 JR 東日本 (is_other)**：站名讀 `JR_East` 的拓樸；`JR_East` 的轉換腳本則在 `OTHER_OPERATORS` 手寫了本線站名，改站名時兩邊要一起改並重轉。
- 臨時特急（踊り子、河津桜、水仙まつり 等）只有逐日掃描到的日期，2027-01 抓的資料到 2027-02-28；2027-03-13 改正後要重爬。

## THE ROYAL EXPRESS

駅探沒有列，手寫在 `script/tourist_trains.json`（`tools/tourist_trains.py`，`tour_only`）。**`JR_East/script/tourist_trains.json` 有同一批車**
（各自把對方的區間寫成他社），主鍵要相同，改時刻、日期時兩邊一起改，再重跑 `tourist_trains.py Izukyu JR_East` → `build_setting.py` → `pack_timetable.py` → `build_tourist.py`。

哪些時刻是確定的：

| 時刻 | 來源 |
|------|------|
| 行駛日、橫浜・伊東・伊豆急下田 的起訖（○○頃） | 官方方案頁 https://www.the-royalexpress.jp/plan/ |
| 去程 伊豆高原 的長時間停車 | 乘車記（2019 年） https://e-tonsuke.net/royalrxpress/ |
| 大船～伊豆高原、回程 伊豆高原～大船 | 借用的臨時特急運行線（踊り子61号＝8061M、58号＝8058M） https://omocchii.hatenablog.com/entry/2025/01/11/090000 |
| 其餘伊豆急線內的途中時刻、回程抵達 伊豆高原 的時刻 | **推估**：以約 54 km/h 行駛、照當天對向列車推算在哪一站會車 |

- 推估的依據：全線單線，伊豆北川、今井浜海岸、城ケ崎海岸 不能會車。照 3029M 在 伊豆高原 會車後 14:09 發車，到 伊東 剛好 14:30，與官方相同。
  2027 年 1 月的 14 個行駛日都核對過，沒有與其他列車在站間相撞；3 月改正後（3/19～20）的會車還沒有班表可以核對。
- 第 2 天有兩種：週末只載客到 伊東（旅客改搭 サフィール踊り子），平日直接回 橫浜。
- 車次番号官方沒有公布，以「1日目」「2日目 ○○行き」代替。回送不畫。
- 沒有收錄：東海道（2027 年 4～7 月）、北海道等其他地區的行程，官方只寫出發與抵達的時間，途中各站的時刻都沒有公布。
