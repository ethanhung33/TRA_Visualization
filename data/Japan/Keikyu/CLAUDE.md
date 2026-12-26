# CLAUDE.md — 京急電鉄 (Keikyu)

> 京急網站條款禁止未經同意轉載站內資訊（https://www.keikyu.co.jp/website-guide.html）。
> 使用者知情後於 2026-12-25 決定併入公開的 `main`；若京急要求下架，移除本目錄與 `data/global.json` 的項目。

## 基本資訊
- **system_id**: `Keikyu`
- **calendar_type**: `WEEKDAY_BITMAP` / **data_fetch_strategy**: `WEEKEND_FILE`（假日曆 `holidays_yearend.json`）
- **timezone_offset**: 9（JST）
- 資料版本：2026-11-21 改正（平日 1,315 班、土休日 1,133 班）

## 資料來源
官方「全線時刻表」PDF（https://www.keikyu.co.jp/ride/kakueki/schedule.html ，一份 145 頁，下載一次即可）。
里程取自 PDF 的「営業キロ」欄。座標來自 Wikidata。PDF 本身不放進版控。

## 路線結構（5 segment）
`main` 本線（泉岳寺–浦賀，里程從泉岳寺起算）、`airport` 空港線、`daishi` 大師線、`zushi` 逗子線、`kurihama` 久里浜線。
站 id 為官方站編號 `KK01`–`KK72`；泉岳寺是都営的 A07，本系統記 `KK00`。

## PDF 解析（`script/timetable.py`）
- 時刻與車次是真正的文字。「レ」（通過）、「‖」（走別條線）、車種標籤是自訂字型，**每頁編碼都不同**，
  以字形輪廓的雜湊辨認（`GLYPHS`）。出現沒看過的字形會中止，表示 PDF 換了字型，要重新對照。
- 每列以站名後的「着／発／〃」定位，整頁必須與 `_DOWN`／`_UP` 樣板完全一致並核對站名，否則中止。改點後若增減列，要改樣板。
- 原稿的小毛病：土休日第 93 頁把「第１・第２」印成「第１・第３」；ウィング号的圖示蓋住京急東神奈川的「レ」（轉換時補上）。

## 轉換（`script/convert_timetable.py`）
- **京急蒲田折返**：羽田空港⇄横浜方面的車拆在上り、下り兩頁（「以下 n ページ」／「n ページから」）。以蒲田的到、發時刻接回；
  同時有兩班時，排除「開回來的方向」，再用只差 1 的車次判定。
- **都営浅草線直通**：附上都営區間（`is_other`，`system_path` 指向 Toei），以車次和泉岳寺的時刻對應。京急的 `836SH` 在都営是 `836H`，
  都営的車次有時加 a、b。需要先有 `data/Japan/Toei`。押上以遠的京成、北総、芝山沿用都営班表裡已接好的他社區間（只列在面板）。重爬京成或京急後，依序重跑京急 → 都営 → 京急的 `convert_timetable.py`。
- **換車種**：同車次、車種不同的兩欄（601B 特急→快特，金沢文庫）標為直通。同車種的兩欄（神奈川新町、金沢文庫止まり）要換車，不標。
- 途中增解結的車廂（後 4 両…）不處理。

## 執行（需要 `py -m pip install pymupdf fonttools`）
```
py data/Japan/Keikyu/script/timetable.py [PDF 路徑]     # 省略路徑則自動下載
py data/Japan/Keikyu/script/build_topology.py
py data/Japan/Keikyu/script/convert_timetable.py
py tools/through_types.py   # 直通車各區間的種別，任一相關系統重轉後都要最後再跑
py tools/validate_system.py data/Japan/Keikyu --timetable-sample 0
```
