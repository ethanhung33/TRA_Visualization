# CLAUDE.md — 富士急行（富士山麓電気鉄道）

單一 segment `fujikyu_line` 富士急行線 大月–河口湖 26.6 km，18 站，全線單線（正式名稱是 大月線＋河口湖線，在 富士山 折返，車都直通所以合成一段）。
大月 起直通 JR 東日本 中央線。`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

## 執行

```
py data/Japan/Fujikyu/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Fujikyu/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，路線 44800，每頁 2 秒）
py data/Japan/Fujikyu/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Fujikyu/script/build_setting.py      # → setting.json（富士回遊 與 JR_East 同色，所以要先有 JR_East 的 setting.json）
py tools/validate_system.py data/Japan/Fujikyu --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 直通 JR 中央線

駅探把直通車列成全程一筆（2103M 從 千葉、2825M 從 東京），JR 官網則在 大月 換番号，`JR_East` 的轉換腳本這樣處理：

| 車 | JR 官網 | `JR_East` 的班表 |
|----|---------|------------------|
| 東京・高尾 直通的普通車 | 1825H→1825M→2825M 三欄 | `join_fujikyu` 把 2825M 接到 1825M 上 |
| 富士回遊（每日 4 往復＋81・78号） | 只列 大月–河口湖，與 あずさ／かいじ 併結 | 留一筆只有富士急區間的車，以 `coupled_with` `split`／`merge` 連到 あずさ／かいじ |
| 富士回遊 93・94号 | 新宿–河口湖 一筆 | 照一般直通車 |

`JR_East` 讀這裡的拓樸認站名，改站名時兩邊都要重轉。**十日市場** 與 JR 横浜線的站同名，寫在 `JR_East` 的 `AMBIGUOUS`。

## 注意

- **官方時刻表**（2026-03-14 改正，2027-01 時的現行版）：各站發車時刻 https://www.fujikyu-railway.jp/station/timetable.php?no=1 （1～18），
  全列車一覽 https://www.fujikyu-railway.jp/pdf/timetable20260314.pdf （文字已轉外框，只能看圖）。
  與駅探逐站核對過，平日、土休日的發車時刻與車種全部相同（到站時刻只有駅探有；官方站頁沒有列 富士回遊 81・78号）。
- **特急**：フジサン特急 93・94号 只在平日、富士回遊 93・94号 沒開的日子行駛（時刻相同，互相替代）。
- **臨時富士回遊的行駛日**（93・94・81・78号）：駅探只掃得到公布的最後一天，期間內全開會被當成每天行駛，所以改取 `JR_East` 班表的日期（JR 官網）。
  因此 `JR_East` 重爬後要接著重跑這裡的 `convert_timetable.py`。
- **車輛不固定**：富士山ビュー特急、フジサン特急 整備時由別的車代替，時刻不變；トーマスランド号 等彩繪車是普通車，官方時刻表有標、駅探沒有，這裡也不標。

## 期限

- **2027-02-21（日）始發～8:00** 寿駅 月台工程，河口湖–谷村町 停駛改代行巴士，東京直通也不開（預備日 2/28）。駅探沒有反映，
  由 `convert_timetable.py` 的 `suspend` 處理（公告的接續電車只開 谷村町–大月，2、6 整班停駛）；`JR_East` 那邊沒有處理，當天 726M、818M 仍畫成從 河口湖 直通。若改到預備日要改 `WORKS_DAY`。
  https://www.fujikyu-railway.jp/news/fujikyu-bus-notice.php
- **2027-03-13 JR 東日本改點**，富士回遊 增加 86・87号；富士急截至 2027-01-02 還沒有公告，公布後兩邊都要重爬。
