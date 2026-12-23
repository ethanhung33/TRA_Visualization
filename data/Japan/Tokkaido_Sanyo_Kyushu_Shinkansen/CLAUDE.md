# CLAUDE.md — 東海道・山陽・九州・西九州新幹線

## 基本資訊
- **calendar_type**: `WEEKDAY_BITMAP`（月曆）
- **data_fetch_strategy**: `WEEKEND_FILE`（平日・休日の 2 ファイル。日ごとの違いは `dates` / `exclude_dates`）
- **show_train_id**: true / **show_train_type**: false
  → `no` に旅客向けの愛称＋号数（例「のぞみ1号」）を格納し、ラベルはそれだけ表示
  （`type` は「のぞみ」のまま＝色分け・車種フィルタ用）。号数は列車番号から求める。
- **timezone_offset**: 9

## 路線結構（4 segment、東海道+山陽+九州 は 1 本に連結）

| segment id | 区間 | 備考 |
|-----------|------|------|
| `tokaido_line` | 東京→新大阪（17 駅） | 新大阪=TOK17 |
| `sanyo_line` | 新大阪→博多（19 駅） | 新大阪=TOK17 共用、博多=SAN18 |
| `kyushu_line` | 博多→鹿児島中央（12 駅） | 博多=SAN18 共用 |
| `nishi_kyushu_line` | 武雄温泉→長崎（5 駅） | 独立（リレーかもめは在来線、未収録） |

**交會站（同一 id でまたぐ段）**：新大阪（`TOK17`）東海道↔山陽、博多（`SAN18`）山陽↔九州。
`main_line` view が `["tokaido_line","sanyo_line","kyushu_line"]` で東京→鹿児島中央を 1 本表示。
のぞみ（東京↔博多）・みずほ/さくら（新大阪↔鹿児島中央）等の直通車は交會站で segment 分割。

## 資料來源と爬取（駅探。navitime は 2026-12 から接続不可＝403）

共用工具 `tools/ekitan.py`。lineId：600 東海道・山陽、700 東海道・山陽・九州、900 山陽・九州、1100 西九州。

- **`?dw=0` / `?dw=2` は代表日 1 日分しか載らない**。臨時のぞみは日ごとに違うため、
  `ekitan.scrape()` をそのまま使うと大半が漏れる（例：東京発 12/25 は 220 本、`dw=0` は 163 本）。
- `?dt=YYYYMMDD` は任意の日付に効く。`timetable.py` は今日から `--until` まで毎日、主要駅（`HUBS`）の
  方向頁を走査し、各列車（tx）の**実際の運転日**を集める。「土曜運休・但し…は運転」等の文字解析は不要。
- HUBS で漏れる列車が無いかを dw=0/dw=2 の全駅走査で確認し、漏れ・取得失敗があれば書き込まず中止。
- `convert_timetable.py` は運転日を `exclude_dates` / `irregular`＋`dates` に変換し、
  毎日の列車集合が走査結果と一致することを確認してから書き込む。
- 列車番号 → 号数は 1000 の剰余（9417A → のぞみ417号、2013G → かもめ13号）。同じ号数で日によって
  別列車の場合は `no` に `|駅id` が付く（前端は `|` より前だけ表示）。
- 臨時列車は JR の季節ごとの発表分（現在 2027-02-28 まで）しか載らない。次の季節が発表されたら
  `tools/ekitan.py` の `PUBLISHED_UNTIL` を更新して再取得する。それより先の日付は定期列車のみ表示される。

**執行**（約 15 分）:
```
py data/Japan/Tokkaido_Sanyo_Kyushu_Shinkansen/script/timetable.py
py data/Japan/Tokkaido_Sanyo_Kyushu_Shinkansen/script/convert_timetable.py
py tools/validate_system.py data/Japan/Tokkaido_Sanyo_Kyushu_Shinkansen --timetable-sample 0
```

## 車種と色
のぞみ（黄）・ひかり（紅）・こだま（青）・みずほ（橙）・さくら（桃）・つばめ（青綠）・かもめ（綠／西九州）。
