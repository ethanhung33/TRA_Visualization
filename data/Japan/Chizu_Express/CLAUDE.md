# CLAUDE.md — 智頭急行 (Chizu Express)

## 基本資訊
- **system_id**: `Chizu_Express`（JR_West が is_other で `data/Japan/Chizu_Express/` を参照するため、この id 固定）
- **路線**: 智頭線（上郡→智頭、14 駅、56.1 km）単一線
- **車種**: 普通 / 特急（特急スーパーはくと・特急スーパーいなば）
- **view_type**: `LINEAR`
- **calendar_type**: `WEEKEND_SELECT` / **data_fetch_strategy**: `WEEKEND_FILE`（全営業日ほぼ同ダイヤ）
- **timezone_offset**: 9（JST）

## 直通運転（is_other）

特急スーパーはくと/いなばは智頭急行を貫通し、両端で JR 西日本へ直通：
- **上郡以西**：JR 山陽本線（岡山・姫路・三ノ宮・大阪・京都 方面）
- **智頭以北**：JR 因美線・山陰本線（鳥取・倉吉 方面、郡家 等）

`convert_timetable.py` がこれらの拓樸外区間を `is_other` segment（id `jr_west`、
`system_name:"JR西日本"`、`system_path:"data/Japan/JR_West/"`）に分離。境界站
上郡(`CZ01`)・智頭(`CZ14`)は智頭急行 id で保存。**JR_West ↔ Chizu_Express は相互に
is_other 参照**しており（JR_West 側は `chizu_express_line`→`data/Japan/Chizu_Express/`）、
両系統が存在するため底部面板からの相互ジャンプが成立する。

## 資料來源と爬取

**里程**: 日本語Wikipedia「智頭急行智頭線」駅一覧の営業キロ。`build_topology.py` に内蔵。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：42300 智頭線。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。
- 種別欄は愛称（スーパーはくと等）→ `TYPES` で「特急…」に変換（端点からの推定は廃止）。

**執行**:
```
py data/Japan/Chizu_Express/script/timetable.py
py data/Japan/Chizu_Express/script/convert_timetable.py
py tools/validate_system.py data/Japan/Chizu_Express --timetable-sample 0
```

## 車種と色
| 種別 | 色（dark/light） |
|------|-----------------|
| 特急スーパーはくと | #9CCC65 / #558B2F（綠；HOT7000 系イメージ） |
| 特急スーパーいなば | #FF7B7B / #C62828（紅） |
| 特急（愛称判定不能の保険） | #FFA270 / #E64A19（橙） |
| 普通 | #B0B0B0 / #969696（灰） |
