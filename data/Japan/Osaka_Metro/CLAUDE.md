# 大阪メトロ（Osaka Metro）

地下鐵 8 線＋新電車（南港ポートタウン線），加上北大阪急行（箕面萱野〜江坂），114 站。平日／土休兩份班表。
北大阪急行收在這裡，是因為它全是御堂筋線的直通車在跑；它的車站在拓樸裡標 `area: "北大阪急行"`，面板會另外框起來。

## 資料來源

駅探（ekitan.com，2026-12-27 取得）：御堂筋線 22200、谷町線 22600、四つ橋線 22400、中央線 22700、千日前線 22500、堺筋線 22300、
長堀鶴見緑地線 22800、今里筋線 56100、南港ポートタウン線 23100。沒有開放資料：ODPT 的公開 API 與官網都沒有提供。
駅探禁止轉載，使用者知情後決定收錄；若對方要求下架，移除本目錄、`data/global.json` 與 `data/Japan/network_spec.json` 的項目。

## 流程

```
py script/build_topology.py      # 維基「駅一覧」→ topology.json（改站序會改車站 id，要跟著改 setting.json 的 map_transfers）
py script/timetable.py           # 站頁 268＋列車頁約 750，約 20 分鐘 → raw_timetable.json（中斷後三天內重跑會接續）；--lines 23100 只重抓一條
py script/timetable.py --lines 23100 --events   # 另抓新電車活動日的臨時班表 → raw_event.json（EVENT_DATES 的日子過了就抓不到）
py script/convert_timetable.py   # → timetable_weekday.json / timetable_holiday.json
```

爬蟲一律單線程、每秒最多兩頁；一遇到 403／429 就停，隔一段時間再重跑，不要換方式繞過。
`Hankyu` 或 `Kintetsu` 重爬後要重跑這裡的 `convert_timetable.py`；反過來不用。

## 特殊處理

- **抓指定日期，不用駅探的平日／休日頁**：那兩頁只是某一個代表日。2026-12-27 抓的時候剛好是 12/28、12/27，都是新電車的活動日，
  班次與平常不同（中ふ頭 平日 508 對 470）。`DATES` 要選沒有活動的日子，重抓前先看[臨時運行公告](https://subway.osakametro.co.jp/guide/relief_service/index.php)。
  其餘 8 條線是用代表日抓的，已逐線以一個站核對 12/28、12/31、1/4、1/9、2/12，與平日／休日完全相同。
- **新電車活動日**：平日「A1」與土休日「M1」兩份臨時班表收在 `raw_event.json`，適用日期寫在 `convert_timetable.py` 的 `EVENT_DATES`
  （平常的車標 `exclude_dates`）。官網每月下旬公告下個月的日期，代號相同就加進去重轉，不必重抓；中ふ頭站已與官網 PDF 核對相同。
  2027-01-10 是另一份「M2」，只有各站 PDF（文字抽不出來），沒有收錄，那天照平常的休日顯示。
- **到達時刻多半是推算的**：站頁只有發車。只有開往北大阪急行、或從江坂發車的御堂筋線列車逐班抓列車頁（有到、發時刻）；
  其餘每種（線、最後發車站、行先）抽查 3 班，終點到達＝前一站發車＋中位數，中間站到＝發。
- **北大阪急行**在駅探沒有自己的站頁，時刻來自御堂筋線直通車的列車頁；若有只在北大阪急行線內跑的車，這裡不會有。
- **直通阪急**（堺筋線 天神橋筋六丁目）：整班車取自 `Hankyu/json/raw_timetable.json`，同樣來自駅探，番号與時刻完全相同，不必重抓。
  阪急途中換番号的車在那份資料裡有內容相同的兩筆。
- **直通近鉄**（中央線 長田）：取自 `Kintetsu` 的成品班表，以它在中央線區間的停靠時刻配對（容許差 1 分）。
- 行先在他社的車對不到、對方有直通車沒用上、或兩班對到同一班，轉換會直接中止、不寫檔。
- **種別**：地下鐵內每站都停。時刻表在堺筋線標的「準急」是阪急區間的種別 → `type` 改成普通，原標示留在 `label`，
  `_types` 依行駛順序列出兩段的種別（面板標題「普通（大阪メトロ） – 準急（阪急）」）。做法同都營、東京メトロ，但在轉換時就處理，不經過 `tools/through_types.py`。
- **番号**：駅探 tx 尾端多半是流水號，不是現場的列車番号 → `show_train_id: false`。各線會重複，加「|車站 id」。
- **站名**用現場的寫法（なんば、なかもず、あびこ），維基與 Wikidata 是漢字（`build_topology.py` 的 `RENAME`、`tools/build_station_geo.py` 的 `KANA_NAMES`）。
- **年末年始** 12/30〜1/3 行駛土休日班表，沒有終夜運轉（[官網公告](https://subway.osakametro.co.jp/guide/relief_service/2026_2027_nenmatsunenshi_dia.php)）→ `holidays_yearend.json`。
- **轉乘**：梅田・東梅田・西梅田、心斎橋・四ツ橋 在系統內相連（`map_transfers`）；與他社異名的轉乘站寫在 `network_spec.json`。
