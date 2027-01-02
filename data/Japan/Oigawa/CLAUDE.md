# CLAUDE.md — 大井川鐵道

兩個 segment：`main_line` 大井川本線 金谷–千頭 39.5 km、`ikawa_line` 井川線（南アルプスあぷとライン）千頭–井川 25.5 km，全線單線，沒有跨公司直通車。
`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

**川根温泉笹間渡–千頭 自 2022 年颱風後不通**，由川根本町的巴士接駁（不收錄）。這段留在拓樸與路網圖，但沒有車，驗證工具會警告 7 站沒有列車停靠；本線的視圖只畫到 川根温泉笹間渡。
所以從 金谷 查不到往井川線的方案，屬正常。

## 執行

```
py data/Japan/Oigawa/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Oigawa/script/timetable.py          # 官網 → raw/*.html、raw_official.json（--parse 只重新解析）
py data/Japan/Oigawa/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Oigawa/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/Oigawa --timetable-sample 0
py tools/pack_timetable.py Japan/Oigawa
py tools/build_tourist.py                         # 運轉日有變時，首頁的觀光列車清單也要重做
```

## 資料源

用官網而不是駅探：官網逐日列出各列車的運轉日。駅探（路線 46400、46300）只有每天開的車，沒有臨時車，也沒反映停駛期間的時刻。

| 內容 | 網址 |
|------|------|
| 本線時刻表＋各列車運轉日（頁面內的 JSON `#ott-opdays`） | https://daitetsu.jp/ft_main |
| 井川線時刻表（官網沒寫運休日；駅探抽查 1～2 月也是每天開） | https://daitetsu.jp/abt |
| 2027-03-13 起 4004M 改時刻 | https://daitetsu.jp/archives/337991 |
| 2027-02-15～19 伐木，合格–川根温泉笹間渡 停駛 | https://daitetsu.jp/ft_main_bassai |
| 2027-01-10 臨時電車「直行」 | https://daitetsu.jp/archives/338153 |
| 2026-12-29～31 パーシー號由トーマス號代開（手寫在 `REPLACED`） | https://thomas.daitetsu.jp/339016 |
| 星空列車的時刻與運轉日（手寫在 `ikawa_line()`） | https://daitetsu.jp/stargazingtrain2026 |

## 轉換規則

- 同一班車在某幾天時刻不同時拆成好幾筆，主鍵為「車次|mmdd」（前端只顯示 | 之前）。
- 伐木期間：定期車全部以 `exclude_dates` 排除，改用公告的表，只收電車的部分，代行巴士不畫。19 日傍晚起恢復全線。
- 1/10 的「直行」沒有公布車次，以「直行 下り1」代替；它取代當天同時刻的 4881M、4083M、4082M。
- 只收 2026-12-01（`FROM`）以後的運轉日，更早的時刻表可能不同。
- 星空列車：只公布 千頭、奥大井湖上 的時刻（途中 アプトいちしろ 停 8 分，時刻未公布，不推估）；只能來回一起買，所以是 `tour_only`。
- 沒有收錄：2027-01-30 的「寝台列車」，只公布 新金谷 18:15 發、翌朝 8:50 到，途中往返幾次、時刻都沒有公布。

## 期限

運轉日在 2027-01 抓取時公布到 2027-04（EL急行、パーシー），トーマス號 2027 年的還沒公布，星空列車到 2027-02-28。公布後重跑上面的流程。
3/13 之後官網會把 4004M 換成新時刻，轉換腳本會警告並略過 `change_0313`，屆時刪掉即可；`closure`、`extra_0110` 的網頁若被撤下，保留本機 `raw/` 裡的那一頁再用 `--parse`；網頁本身只在本機，`raw-data` 分支備份的是解析後的 `raw_official.json`。
