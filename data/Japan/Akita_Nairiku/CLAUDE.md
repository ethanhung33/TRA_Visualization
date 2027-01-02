# CLAUDE.md — 秋田內陸縱貫鐵道

單一 segment `nairiku_line` 秋田内陸線 鷹巣–角館 94.2 km，29 站，全線單線，沒有跨公司直通車。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）；班次每天相同，兩檔只差在 急行もりよし 由哪輛觀光車擔當。

## 執行

```
py data/Japan/Akita_Nairiku/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Akita_Nairiku/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，路線 42000）
py data/Japan/Akita_Nairiku/script/convert_timetable.py  # → timetable_weekday/holiday.json，並依 tourist_cars.json 拆出觀光車輛
py data/Japan/Akita_Nairiku/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/Akita_Nairiku --timetable-sample 0
py tools/pack_timetable.py Japan/Akita_Nairiku
py tools/build_tourist.py                                # tourist_cars.json 有變時，首頁的觀光列車清單也要重做
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **官方時刻表**（2025-03-15 改正，2027-01 時仍是現行版）：https://www.akita-nairiku.com/timetable/ 的 PDF。29 班的各站發車時刻已與駅探逐站核對，全部相同（到站時刻只有駅探有）。
- **種別**：駅探把 もりよし 標成「特急」，官方是急行，由 `convert_timetable.py` 改正；若不是剛好 3 班會中止。
- **觀光車輛「鉄の3兄弟」**：秋田マタギ号、笑EMI、秋田縄文号 在週末擔當 急行もりよし 1～3 號，時刻不變，不必預約（另需急行券）。
  哪天是哪一輛手寫在 `script/tourist_cars.json`，照官方行事曆逐日抄（https://www.akita-nairiku.com/topics/?p=2918 ，「随時更新」）。
  目前公布到 2027-02-07。官方另有「第 1・2・4・5 土曜＝マタギ号…」的通則，但行事曆本身就有例外（1/16 是 笑EMI），所以之後的日子不套用通則，只顯示 急行もりよし。
- **企劃列車不另外收錄**：ごっつお玉手箱列車（角館 11:50→阿仁合 13:14）與 秋田の酒蔵列車（角館 11:05→鷹巣）的時刻就是 212D 與 急行もりよし2号。
- **站名**：本線的 鷹巣 與 JR 的 鷹ノ巣 是同一處，寫在 `network_spec.json` 的 `extra_transfers`；角館 同名，自動配對。
- **座標**：鷹巣 在 Wikidata 會對到別處的同名站，阿仁合 的座標填成荒瀬，兩站寫在 `build_station_geo.py` 的 `FIXED`。

## 期限

2027-03-13 JR 東日本改點，本線截至 2027-01-02 還沒有公告；公布後要重爬。
春天（4 月）往年有 臨時列車「快速かたくり号」，行駛期間 急行もりよし 的時刻也會變，公布後一併處理。
