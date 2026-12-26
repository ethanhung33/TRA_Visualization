# 東京モノレール（東京單軌電車）

羽田空港線一條，11 站、17.8 km，路線愛稱「東京パノラマライン」。平日／土休兩份班表，臨時車另記行駛日。

## 資料來源

駅探（ekitan.com，lineId 12700，2026-12-26 取得）。ODPT 的公開 API 沒有東京モノレール。
駅探禁止轉載，使用者知情後決定收錄；若對方要求下架，移除本目錄、`data/global.json` 與 `data/Japan/network_spec.json` 的項目。

## 流程

```
py script/build_topology.py      # 維基「駅一覧」→ topology.json
py script/timetable.py           # 約 200 頁、約兩分鐘 → raw_timetable.json、raw_dates.json（中斷後三天內重跑會接續）
py script/convert_timetable.py   # → timetable_weekday.json / timetable_holiday.json
```

爬蟲一律單線程、每秒最多兩頁；一遇到 403／429 就停，隔一段時間再重跑，不要換方式繞過。

## 特殊處理

- **站名**：拓樸用正式站名「モノレール浜松町」，駅探寫「浜松町」→ `RENAME`。
- **番号**：駅探 tx 尾端。空港快速 以 `G` 開頭、区間快速 以 `F` 開頭、普通 只有數字；奇數往機場、偶數往浜松町。
- **到達時刻是推算的**：站頁只有發車時刻。列車頁每種（種別、最後發車站、行先）只抽查 3 班：
  終點到達＝最後一站發車＋中位數；昭和島 到達＝前一站發車＋中位數（普通車在這裡等快速通過，停 2〜3 分）。誤差 1 分以內。
  其他站不列到達時刻，到＝發。
- **轉乘**：京急 羽田空港第1・第2ターミナル 與第2航廈算同一站，與第1航廈只算步行轉乘（`network.json` 的 `walk`，由 `build_network.py` 自動判斷）；
  兩個航廈若都算同一站，選線時就分不開。
- **行駛日**：平日／休日頁只列某一個代表日 → `timetable.py` 逐日掃 天王洲アイル 與 羽田空港第3ターミナル
  （前者 普通、区間快速 都停，後者 空港快速 停，合起來涵蓋所有車）到 `ekitan.PUBLISHED_UNTIL`。
  tx 中段是流水號，會隨資料批次改變 → 以番号＋在這兩站的時刻、種別認車。掃描範圍以外的日子不顯示臨時車。
- 年末年始行駛土休日班表（[官網公告](https://www.tokyo-monorail.co.jp/news/pdf/press_20261209.pdf)，2026/12/30〜2027/1/3）→ `holidays_yearend.json`。
