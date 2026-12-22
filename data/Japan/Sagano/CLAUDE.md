# CLAUDE.md — 嵯峨野観光鉄道（嵐山小火車 / トロッコ列車）

## 基本資訊
- **system_id**: `Sagano`
- **路線**: 嵯峨野観光線（単一線・4 駅）トロッコ嵯峨→トロッコ嵐山→トロッコ保津峡→トロッコ亀岡（7.3 km）
- **車種**: トロッコ列車（1 種のみ。駅探では「嵯峨野」表示 → convert で `トロッコ` に統一）
- **view_type**: `LINEAR`
- **timezone_offset**: 9（JST）

## 営運日（重要・新方式 SINGLE_FILE）

全営業日で**同一ダイヤ**（平日/土休の別なし）。ただし定期運休あり：
- **水曜は原則運休**（行楽期は運行。営業日は駅探の運転日テキストから取得）
- **冬季運休**（12/30〜2 月末）

→ 専用の表示方式を採用（既存の WEEKEND_FILE/DAILY_FILE では合わない）：
- `data_fetch_strategy: "SINGLE_FILE"` — 全年共用の単一ファイル `timetable/timetable_all.json` を読む
  （毎日同一ダイヤなので逐日ファイルは作らない）
- `calendar_type: "WEEKDAY_BITMAP"` — 月曆 UI を流用
- `available_dates.json` に**営業日のみ**を列挙 → flatpickr の `enable` で**公休日は月曆上で反灰・選択不可**
- `calendar_note`（setting.json）— 月曆下に「毎週水曜運休・冬季全休」の注記を表示（汎用フィールド）

`available_dates.json` は `script/available_date.py` が今日から約 13 ヶ月分を生成（水曜・冬季を除外）。

## 資料來源と爬取

**里程**: 日本語Wikipedia「嵯峨野観光線」駅一覧の営業キロ。`build_topology.py` に内蔵。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：43500。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。
- 定期列車の運転日テキストに季の営業日が全て載る → `available_date.py` がそれを使う。
  未発表の季は「水曜運休＋冬季全休」で推定。臨時列車（8127 等）は `irregular`＋`dates`。

**執行**:
```
py data/Japan/Sagano/script/timetable.py
py data/Japan/Sagano/script/convert_timetable.py
py data/Japan/Sagano/script/available_date.py
py tools/validate_system.py data/Japan/Sagano --timetable-sample 0
```

## 車種と色
| 種別 | 色（dark/light） |
|------|-----------------|
| トロッコ | #FF8A65 / #BF360C（復古橘紅） |
