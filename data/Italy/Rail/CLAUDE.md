# 義大利鐵路

Trenitalia、Trenitalia Tper（艾米利亞－羅馬涅的區間車）、Trenord、Italo 放在同一個系統：共用同一批軌道與車站。
期間 2026-12-25～2027-06-12（各家都有資料的範圍）。

## 資料來源（檔案放 `raw/`，不進版控）

| 檔案 | 內容 | 來源 |
|------|------|------|
| `mdb-3569-*.zip` | Trenitalia GTFS（含每班車的軌跡） | [Mobility Database mdb-3569](https://mobilitydatabase.org/feeds/gtfs/mdb-3569)，`https://files.mobilitydatabase.org/mdb-3569/latest.zip` |
| `mdb-855-*.zip` | Trenord GTFS，CC BY 4.0（須標示來源） | 倫巴底大區開放資料，經 `https://files.mobilitydatabase.org/mdb-855/latest.zip` |
| `IT-IT-ITALO_L1_*.xml.gz` | Italo，NeTEx | 義大利 NAP（交通部的國家資料入口）`https://www.cciss.it/nap/mmtis/public/en/catalog`，檔名 `IT-IT-ITALO_L1.xml.gz` |
| `Regionale_Emilia_*.pdf` | Trenitalia Tper，370 頁的時刻表 | `https://www.trenitalia.com/content/dam/trenitalia/allegati/info/orario-digitale/orari-regionali/Regionale_Emilia.pdf`（沒有開放授權條款；改點後會換成新檔，舊檔要自己留） |

`script/tper_stations.json` 是手工整理的：PDF 站名的對照，以及其他資料沒有的 160 站（座標取自 OpenStreetMap，ODbL，須標示來源）。

## 更新流程（在 repo 根目錄；換上新檔後要改 `feed.py` 的 `FIRST`、`LAST`，與 `tper.py` 的 `START`、`END`、`HOLIDAYS`）

```
py data/Italy/Rail/script/tper_pdf.py            # 換了 PDF 才需要；要先 py -m pip install pymupdf
py data/Italy/Rail/script/build_topology.py      # 有新站或新路線才需要；會列出沒收到的邊，-v 印出每條線的車站
py data/Italy/Rail/script/convert_timetable.py   # 時刻表、行駛日表、可用日期
py data/Italy/Rail/script/build_setting.py       # 改視圖或顏色時
py tools/build_station_geo.py Italy/Rail         # 拓樸有變時（主控台非 UTF-8 時先設 PYTHONUTF8=1）
py tools/validate_system.py data/Italy/Rail --timetable-sample 0
```

## 重點

- **沒有收的車**：各地的地方私鐵（EAV、FSE、Ferrovie della Calabria…）。巴士一律不收，Aosta、Campobasso，
  以及由巴士代行的 Ferrara–Codigoro、Bologna–Budrio 因此沒有列車。
- **Trenitalia Tper 只有 PDF**：`tper_pdf.py` 照框線把每一欄（一個車次）讀出來，`tper.py` 解讀行駛日。
  行駛日＝時刻左邊的符號（工作日、假日…）再套上頁邊註腳（Si effettua／Sospeso …）；看不懂的註腳會直接報錯，不會默默略過。
  同一班車分散在好幾個時刻表，依車次逐日合併。斜體的站名列是接續的別班車，不能讀。
  PDF 也列了 Trenitalia 自家的車，可用來驗證：與 GTFS 共同的 8,507 個停站有 8,475 個時刻完全相同，
  566 個車次有 484 個全年行駛日完全相同（其餘多半差 1、2 天，因為 PDF 是 12/12 的版本）。
- **走哪條路**：Trenitalia 看軌跡（`feed.py` 的 `_read_tracks`），所以高鐵新線（`av_`、`dd_`）與平行的傳統線分得開；
  Trenord、Italo 沒有軌跡，在推出來的路網上找路，高速列車優先走 `HIGH_SPEED`。`build_topology.py` 的 `LINES` 只寫起訖與必經站。
- **IC、夜車、EuroCity 不走 25 kV 新線**：來源的軌跡會把它們畫在新線上，不能照用（時速只有 60～130 公里；2026-03-07～08
  傳統線施工、新線照常時，它們改繞 Verona）。`_leave_new_lines` 只把新線那一段換成傳統線；3 kV 的 Direttissima（`dd_`）不受限。
- **Trenitalia 的行駛日** 讀 `busone_calendar.json`：GTFS 自己的 calendar 在 2026-12-26～2027-01-03 混有暫定的假資料。
- **站 id** 是 Trenitalia 的站碼；Trenord 的代碼去掉開頭字母就是同一套，例外寫在 `SAME`、`ALIAS`。
  只有 Tper 停的站用 `ER_站名`。
- **Trenord 車次**尾碼 A 是代行巴士，不收。
- **Italo 的紀錄是「可以買的票」**，不是列車：同一班車有好幾筆部分區間，`8970_9904` 這種是轉乘組合。
  `_italo` 拆開後依車次合併，一天約 90～120 班。
- **車次會撞號**（Trenitalia 與 Trenord 各編各的）：同一天的第二班加 `|2`。
- **分割、併結**：來源把分割後的兩段各記全程（夜車 1955 到 Palermo 與 Siracusa、TILO 的 S10 與 S50）。
  `split_runs` 只留一筆全程，另一筆從分割站開始，以 `coupled_with` 相連。
- **Catania～Siracusa** 到 2027-01 底停駛，夜車只到 Catania；是來源如此，不是漏接。
- **境外**：瑞士（Airolo、Locarno、Brig）、奧地利（Lienz）、法國（Modane、Tenda 線）用 `area` 標示，再過去列為 `is_other`。
- **路網圖只有地理圖**：車站太多，自動示意圖會扭曲（`tools/build_station_geo.py` 的 `GEO_ONLY`）。
