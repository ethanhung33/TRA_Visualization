# CLAUDE.md — 名古屋鉄道 (Meitetsu)

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`（＋`holidays.json`）／**data_fetch_strategy**: `WEEKEND_FILE`
- **view_type**: 全 `LINEAR`；17 個 preset（`script/build_setting.py::PRESETS`）
- 規模：20 線（三河線拆海線/山線 → 21 segment）、276 站；平日 3,568 筆、土休 3,265 筆
  （種別變更會把一班車拆成多筆）
- 目前資料：2026-03-14 改正

## 資料源：名鐵官方「路線別時刻表」PDF

<https://www.meitetsu.co.jp/train/timetable/index.html>，約 60 個 PDF
（`YYYYMMDD_<線>_<W|H><1|2>.pdf`；W 平日 H 土休、1 下り 2 上り；`kai_` 為訂正版）。
含真實列車番号、完整停靠/通過順序、種別變更與併結註記，請求數只有幾十個。

未採用：navitime（2026-12 整站 403）、駅探（robots.txt 對一般爬蟲禁止列車頁）。

## 執行

```
py data/Japan/Meitetsu/script/build_topology.py     # 維基 → topology.json
py data/Japan/Meitetsu/script/timetable.py          # PDF → raw_timetable.json（需 poppler）
py data/Japan/Meitetsu/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Meitetsu/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/Meitetsu --timetable-sample 0
```

- `timetable.py` 需要 poppler 的 `pdftotext -bbox`；Git for Windows 內附的 xpdf 版不行（腳本會自動找 winget 安裝的）。
- PDF 快取在系統暫存目錄；改正後檔名日期會變，自動抓新檔。

## 特殊處理

- **版面解析**（`parse_pdf.py`）：純座標，不靠表格線。標籤欄可能在左或右；粗體數字會被逐字拆開；
  同一欄可跨子表接續（`↓`／空白）或換成另一班車（出現新番号）。
- **同番號合併**：番号在不同線會重複使用（783 同時是尾西・三河・瀬戸・本線的車），
  所以只有「番号相同**且**共用站時刻吻合」的欄才合併。重複番号的 id 為 `番号|首站id`。
- **種別變更**（記事「神宮前から準急」）→ 拆段，id 加 `_2`、`_3`，`coupled_with direct` 相接。
- **換番號直通**：平日 6784→783 在津島，由始発/終着時刻互相對應自動偵測。
- **併結**（註腳「※1津島で760列車に併結」）→ `coupled_with merge`；只有平日 15 組。
- **地下鐵直通**：鶴舞線（上小田井–赤池）、上飯田線（上飯田–平安通）為 `is_other`；
  全程在地下鐵內的班次略過。官方沒印番号的班次 id 為 `番号なし|N`。
- **不定期**：築港線 `*` 番号，官方未公布運轉日 → 種別標為「普通（不定期）」，每天都顯示。
- **犬山線里程**：起點是無車站的枇杷島分岐点，`build_topology.py` 改以東枇杷島為 0。

## 自動對帳

`convert_timetable.py` 會核對：官方始発/終着時刻（約 3,270 欄）、各頁標示種別、相鄰站是否在拓樸上相鄰、
時刻倒流、併結對象。2026-03-14 改正版全數吻合；改正後若印出 ⚠️ 請先查 PDF 版面是否改變。
