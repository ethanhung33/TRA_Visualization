# 東京メトロ

9 條線（銀座、丸ノ内＋分岐線、日比谷、東西、千代田、有楽町、半蔵門、南北、副都心），144 站。平日／土休兩份班表。

## 資料來源

東京メトロ官網「乗換・時刻表」`https://transfer.tokyometro.jp`（2026-12-25 取得；平日＝2027-01-04、休日＝2027-01-10 的班表）。
robots.txt 沒有限制，但頁尾註明**禁止轉載、複製、改變**。使用者知情後於 2026-12-25 決定併入公開的 `main`；若對方要求下架，移除本目錄與 `data/global.json` 的項目。
沒有開放授權可用：ODPT 的東京メトロ時刻表需註冊，且授權條款禁止公開可還原的加工資料。

| API | 內容 |
|---|---|
| `/api/timetable?numbering=G01&lang=ja` | 一站兩個方向、平日＋休日的全部發車：內部 id、列車番号、種別、行先 |
| `/api/stop?numbering=G01&operation=<id>&datetime=<ISO 時刻>&lang=ja` | 單一列車的停靠站，有到達時刻 |

分岐線站號是 `Mb03`～`Mb05`；`I01`～`I03`（三田線）用來補 目黒→白金高輪 北行的三田線列車。

## 流程

```
py script/build_topology.py      # 維基「駅一覧」→ topology.json（改站序會改車站 id，要跟著改 setting.json 的 map_transfers）
py script/timetable.py           # 188 次請求、約 9 分鐘 → raw_timetable.json（中斷後重跑會接續）
py script/arrivals.py            # 抽查終點到達時刻，約 200 次 → raw_arrivals.json（查過的組合不重查）
py script/through.py             # 直通東急的車逐班查，約 2,900 次、間隔 0.5 秒、半小時 → raw_through.json（中斷後重跑只補沒查過的）
py script/convert_timetable.py   # → timetable_weekday.json / timetable_holiday.json
```

爬蟲一律單線程、間隔 2 秒（`through.py` 只在改點後跑一次，用 0.5 秒）；遇到 403／429 就停，不要重試或換方式繞過。

## 特殊處理

- **串車**：同一班車在各站的 id 相同。官網在綾瀬、小竹向原、中野坂上會換 id，以「同組路線＋番号＋方向＋15 分內」接回。
  銀座線與丸ノ内線會用相同番号，所以要分路線組；重複的番号加 `|組` 後綴。
- **到達時刻**：各站時刻表只有發車。終點與直通邊界站＝前一站發車＋抽查的行駛分鐘（中位數，誤差約 ±1 分）；邊界站不停車的特急（ロマンスカー、THライナー、S-TRAIN）查不到，用同區間一般列車的時間推算；中間站的到達＝發車。
- **直通他社**：只畫到邊界站（代々木上原、綾瀬、中野、西船橋、北千住、押上、渋谷、赤羽岩淵、目黒、小竹向原、和光市）。
  公司代碼：113＝メトロ、4＝JR 東日本、73＝小田急、92＝西武、120＝東急、121＝都営、123＝東武、124＝東葉高速、154＝埼玉高速。
  JR 端的番号是メトロ番号去掉開頭 A/B（`B903S` → `903S`）。
- **東西線⇄JR**：JR 區間（中野⇄三鷹、西船橋⇄津田沼）從本專案的 `JR_East` 班表補成 `is_other` 段（`JRThrough`），
  所以 JR_East 重爬後要重跑這裡的 `convert_timetable.py`。千代田線⇄常磐緩行線不用補，JR_East 已記有 Metro 區間與綾瀬的直通標記。
  小田急、東武、西武、東葉、埼玉高速還沒有接上，列車只畫到邊界站
  （`/api/stop` 也查得到這些區間；`raw_through.json` 存的是整班車，直通東急的車已含東武等時刻，只是還沒用）。
- **直通東急**（`TokyuThrough`）：目黒／渋谷 以遠的停靠時刻來自 `raw_through.json`，新横浜以遠記為相模鉄道、横浜以遠記為横浜高速鉄道。
  東急段連到 `Tokyu`；相鉄、横浜高速還沒收錄，段上沒有 `system_path`，面板只列站名時刻，收錄後在 `TokyuThrough.PATHS` 填上路徑、重跑轉換即可。
  `Tokyu` 的直通車時刻與番号取自這裡的 `raw_through.json`、`raw_timetable.json`，重抓後要接著重做 `Tokyu`。
  Metro 改點後 id 會變，要刪掉 `raw_through.json` 重抓。
- **三田線⇄南北線共用區間**（目黒～白金高輪）：白金高輪以北從本專案的 `Toei` 班表補成 `is_other` 段（`MitaThrough`，車次＋白金台時刻配對），
  所以 Toei 重爬後也要重跑這裡的 `convert_timetable.py`。
- **種別途中改變**（東西線快速過東陽町後顯示各駅停車等）：整班車取優等種別。
- 有楽町線與副都心線共用的 和光市〜小竹向原 是獨立 segment `wako_kotake`。
