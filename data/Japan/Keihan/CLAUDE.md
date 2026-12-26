# CLAUDE.md — 京阪電氣鐵道 (Keihan)

## 基本資訊

- **calendar_type**: `WEEKEND_SELECT`（平日 / 土休日兩檔）
- **view_type**: `LINEAR`
- **時刻表策略**: `WEEKEND_FILE`（`timetable_weekday.json` / `timetable_holiday.json`）
- **範圍**: 京阪全 8 線。

## 路線結構（8 segment）

| segment | 路線 | 區間 | id 範圍 |
|---------|------|------|---------|
| `keihan_main` | 京阪本線 | 淀屋橋→三条 | KH01–KH40 |
| `oto_line` | 鴨東線 | 三条→出町柳 | KH40,KH41,KH42 |
| `nakanoshima_line` | 中之島線 | 中之島→天満橋 | KH54,KH53,KH52,KH51,KH03 |
| `katano_line` | 交野線 | 枚方市→私市 | KH21,KH61–KH67 |
| `uji_line` | 宇治線 | 中書島→宇治 | KH28,KH71–KH77 |
| `keishin_line` | 京津線 | 御陵→びわ湖浜大津 | KS01–KS06,OT12 |
| `ishiyama_line` | 石山坂本線 | 石山寺→坂本比叡山口 | OT01–OT21 |
| `cable_line` | 鋼索線 | ケーブル八幡宮口→山上 | CB01,CB02 |

**交會站（同一 id 跨 segment 共用，各段各自的 km）**：
三条(KH40 本線↔鴨東)、天満橋(KH03 本線↔中之島)、枚方市(KH21 本線↔交野)、
中書島(KH28 本線↔宇治)、びわ湖浜大津(OT12 京津↔石山坂本)。

**重要**：(1) 不重疊原則——每段實體路段只屬一個 segment，交會站只共用節點。
(2) 鋼索線下站為「ケーブル八幡宮口」（非石清水八幡宮）→ 與本線無共用站、獨立。
(3) 大津線群（京津＋石山坂本）為與京阪線群實體分離的獨立網，於びわ湖浜大津相接。

時刻表轉換採 TRA 式多 segment 切分（見下）。

## 資料來源與爬取

**里程**: 日本維基百科「京阪本線」「京阪鴨東線」駅一覧（営業キロ）。
腳本 `script/build_topology.py` 內嵌已校正的站名+里程清單，產生 `topology.json` 與 `station_name_to_id.json`。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：17200 京阪本線・鴨東線、57000 中之島線、17500 交野線、17300 宇治線、17400 京津線、17600 石山坂本線。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。
- **鋼索線（男山ケーブル）は駅探に無い** → 2026-06 の navitime データを `raw_cable.json` に保存して流用。

**執行**:
```
py data/Japan/Keihan/script/timetable.py
py data/Japan/Keihan/script/convert_timetable.py
py tools/validate_system.py data/Japan/Keihan --timetable-sample 0
```

## 特殊邏輯

- **直通京都地下鐵東西線**（`add_other`）：京津線直通車在 御陵 以西的停站補成 `is_other` 段（原始資料就有，先前被丟掉）。
- **多 segment 切分** (`convert_timetable.py::compile_train`，移植自 TRA `compile_train_data`)：依拓樸判斷每站所屬 segment，相鄰兩站取共同段；換段時於交會站切開（交會站同時為前段末站、後段首站）。
- **站名正規化** (`norm_name`)：NFKC + 去除「（…）」後綴與「駅」字（三条（京都府）→ 三条）。
- **跨夜**：stops 序列時間遞減則 +1440。
- **dwell 時刻**：停留站（待避/緩急接續）用 `dd.from-to-time`（着<br>発兩時刻），一般站用 `dd.time`；parser 兩者都收（否則該停靠點會整個漏掉）。
- **通過站**：駅探只列停靠站、不標通過，故 `v` 不產生 2（PASS）；急行/特急直接畫停靠點間連線即為正確 Marey 行為。
- **支線區間車**：純支線往返車（如私市↔枚方市）切分後幹線片段不足 2 站會被捨棄。

