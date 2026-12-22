# CLAUDE.md — 阪神電気鉄道 (Hanshin)

## 基本資訊
- **system_id**: `Hanshin`
- **calendar_type**: `WEEKEND_SELECT`（平日 / 土休）
- **data_fetch_strategy**: `WEEKEND_FILE`
- **timezone_offset**: 9（JST）

## 路線結構（3 segment）

| segment | 路線 | 区間 | 備考 |
|---------|------|------|------|
| `main_line` | 本線 | 大阪梅田→元町（33 駅） | 大物=なんば線・武庫川=武庫川線と交會 |
| `namba_line` | なんば線 | 大阪難波→大物（10 駅） | 大物=本線と共用 |
| `mukogawa_line` | 武庫川線 | 武庫川→武庫川団地前（4 駅） | 武庫川=本線と共用 |

**交會站（同一 id でまたぐ段）**:
- 大物（`HS08`）: 本線 ↔ なんば線
- 武庫川（`HS12`）: 本線 ↔ 武庫川線

`namba` view は `["namba_line", {"id":"main_line","start":"大物","end":"神戸三宮"}]` で
大阪難波→神戸三宮の直通ルートを 1 本の LINEAR として表示。

**交會站通過の補完**：快速急行 など一部の列車は交會站 大物 を**通過**するため停靠表に
大物が無く、出来島(なんば線)→尼崎(本線) が隣接して共通 segment を持たない。
`compile_train` は隣接 2 站に共通 segment が無い場合、両 segment を繋ぐ交會站
（大物）を里程比例で時刻内插して **v=2（通過）** として挿入し、2 segment を接続する
（TRA の `compile_train_data` と同手法）。これが無いと該当列車が運行図に出ない。

## 直通運転（is_other）

`convert_timetable.py` が prefix/suffix の拓樸外区間を運営者ごとに `is_other` segment へ分離
（境界站は阪神 station id で保存）。運営者は駅名セットで判定（`_KINTETSU` / `_KOBE_KOSOKU` /
それ以外＝山陽電鉄）。

| 直通先 | seg id | system_path | 例 |
|--------|--------|-------------|----|
| 近鉄（なんば線→大阪難波） | `kintetsu` | `data/Japan/Kintetsu/`（建置済→リンク可） | 近鉄奈良・大和西大寺 方面 |
| 神戸高速鉄道（本線→元町以西） | `kobe_kosoku` | なし（未建置→「尚未建置」通知） | 高速神戸・新開地 |
| 山陽電鉄（神戸高速の更に西） | `sanyo` | `data/Japan/Sanyo/` | 山陽姫路・須磨浦公園 方面（直通特急） |

直通特急は 元町以西で 神戸高速→山陽 と運営者が変わるため、1 本の suffix が
`kobe_kosoku` + `sanyo` の 2 segment に分割される。

## 資料來源と爬取

**里程**: 日本語Wikipedia 各線「駅一覧」の営業キロ。`build_topology.py` に内蔵。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：20700 本線、20500 阪神なんば線、20600 武庫川線。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。

**執行**:
```
py data/Japan/Hanshin/script/timetable.py
py data/Japan/Hanshin/script/convert_timetable.py
py tools/validate_system.py data/Japan/Hanshin --timetable-sample 0
```

## 車種と色
| 種別 | 色（dark/light） |
|------|-----------------|
| 直通特急 | #FF4D9E / #AD1457（洋紅） |
| 特急 | #FF5252 / #C62828（紅） |
| Ｓ特急 | #C77DFF / #6A1B9A（紫） |
| 区間特急 | #C99A5B / #6D4C41（棕） |
| 快速急行 | #FFCA5F / #EF6C00（金） |
| 急行 | #FF9472 / #D84315（橙） |
| 区間急行 | #8FC9FF / #1565C0（淺藍） |
| 準急 | #86D98A / #2E7D32（綠） |
| 区間準急 | #5BD1C4 / #00796B（青綠） |
| 普通 | #B0B0B0 / #969696（灰） |
