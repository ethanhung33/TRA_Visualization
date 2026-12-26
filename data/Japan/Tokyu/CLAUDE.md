# 東急電鉄

9 條線（東横、目黒、東急新横浜、田園都市、大井町、池上、東急多摩川、世田谷、こどもの国），98 站。平日／土休兩份班表。

## 資料來源

駅探（ekitan.com，2026-12-25 取得）。駅探與東急都禁止轉載，使用者知情後決定收錄；若對方要求下架，移除本目錄、`data/global.json` 與 `data/Japan/network_spec.json` 的項目。

查過但不用的來源：
- 東急官網 `https://www.tokyu.co.jp/railway/timetable/index.html`：每站一份時刻表 PDF（共 216 份），抽樣的一份只抽得出標題；連續請求會回 403。
- 東急官網連到的 `transfer.navitime.biz`：直接回 403。
- ODPT `tokyu__r_station_timetable`：チャレンジ2026 限定授權，不能公開使用。
- 東京メトロ的 API 查不到東急的站號。

## 流程

```
py script/build_topology.py      # 維基「駅一覧」→ topology.json
py script/timetable.py           # 約 1,900 頁、每秒最多兩頁、約 20 分鐘 → raw_timetable.json（中斷後三天內重跑會接續）
py script/convert_timetable.py   # → timetable_weekday.json / timetable_holiday.json
py ../../../tools/through_types.py   # 直通車各區間的種別，任一相關系統重轉後都要最後再跑
```

爬蟲一律單線程；一遇到 403／429 就停，隔一段時間再重跑，不要換方式繞過。

順序：東京メトロ改點時先重抓 `Tokyo_Metro`（含 `through.py`），再重抓這裡，因為直通車的到發時刻取自 `Tokyo_Metro/json/raw_through.json`，列車番号取自它的 `raw_timetable.json`。

## 抓取方式

- 一站一頁就含兩個方向；同一班車在各站的 `tx` 相同，所以 234 頁就能串出所有車的發車時刻。
- 直通メトロ的車以「所有發車站時刻都相同」與 `raw_through.json` 配對，不再逐班抓。
- 其餘在東横、目黒、新横浜、田園都市、大井町線的車逐班抓（要待避站的到達時刻與他社區間）。
- 池上、多摩川、世田谷、こどもの国線沒有待避：每種（最後一個發車站、行先）抽查 3 班，中間站到達＝發車，終點到達＝前一站發車＋抽查的中位數。

## 特殊處理

- **列車番号**：直通メトロ的車用 Metro 的番号（跨公司合併靠它），其餘是駅探 `tx` 尾端的 6 碼。重複時加 `|首站 id`。
- **複々線**：田園調布〜日吉（東横／目黒）、二子玉川〜溝の口（田園都市／大井町）各自是 segment、車站 id 相同，依列車的其他停靠站判斷走哪一條；
  大井町線直通田園都市線的車在溝の口才換到田園都市線。
- **直通他社**（`outward`）：從邊界站往外走，在公司交界換公司。東京メトロ、都営、東武、西武有連結，相鉄、横浜高速、埼玉高速還沒收錄，收錄後在 `PATHS` 補路徑。
- **S-TRAIN**：不停 小竹向原，駅探 會從 池袋 直接跳到 石神井公園 → 在 小竹向原 插入通過點（`add_border`），時刻取自 `Tokyo_Metro` 班表（`pass_times`），所以 Tokyo_Metro 重轉後 S-TRAIN 要跟著重轉。
- **種別**：`各駅停車:二子新地、高津停車` 之類的附註去掉；`Fライナー` 是東横線特急。大井町線的 Q SEAT 在駅探只標急行。
- 年末年始（12/30〜1/3）行駛土休日班表 → `holidays_yearend.json`。
