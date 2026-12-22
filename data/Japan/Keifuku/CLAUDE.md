# CLAUDE.md — 京福電気鉄道（嵐電 / Randen）

## 基本資訊
- **system_id**: `Keifuku`
- **路線**: 嵐山本線（四条大宮→嵐山、13 駅）、北野線（北野白梅町→帷子ノ辻、10 駅）
- **車種**: 普通（路面電車、1 種のみ。色は嵐電の京紫イメージで紫）
- **view_type**: `LINEAR`（両線）
- **calendar_type**: `WEEKEND_SELECT`（平日/土休で班数が僅かに異なる）
- **data_fetch_strategy**: `WEEKEND_FILE`
- **timezone_offset**: 9（JST）

## 路線結構（2 segment）

| segment | 路線 | 区間 | 備考 |
|---------|------|------|------|
| `arashiyama_main` | 嵐山本線 | 四条大宮→嵐山（13 駅） | 帷子ノ辻=北野線と交會 |
| `kitano_line` | 北野線 | 北野白梅町→帷子ノ辻（10 駅） | 帷子ノ辻=嵐山本線と共用 |

**交會站**: 帷子ノ辻（`RD08`）— 両 segment で同一 station id を共用（km は本線 5.2 / 北野線 3.8）。
北野線↔嵐山本線の直通車（少数）は compile 時に帷子ノ辻で 2 segment に切り分けられる。

## 資料來源と爬取

**里程**: 日本語Wikipedia「京福電気鉄道嵐山本線 / 北野線」駅一覧の営業キロ。`build_topology.py` に内蔵。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：18000 嵐山本線、17900 北野線。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。

**執行**:
```
py data/Japan/Keifuku/script/timetable.py
py data/Japan/Keifuku/script/convert_timetable.py
py tools/validate_system.py data/Japan/Keifuku --timetable-sample 0
```

## 車種と色
| 種別 | 色（dark/light） |
|------|-----------------|
| 普通 | #B98EFF / #6A1B9A（京紫） |
