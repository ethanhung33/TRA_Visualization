# CLAUDE.md — 叡山電鉄 (Eizan)

## 基本資訊
- **calendar_type**: `WEEKEND_SELECT`（平日 / 土休日兩檔）
- **view_type**: `LINEAR`
- **時刻表策略**: `WEEKEND_FILE`（`timetable_weekday.json` / `timetable_holiday.json`）
- 京都的小型 2 線系統。叡山ケーブル/ロープウェイ屬京福電鉄，不在此系統。

## 路線結構（2 segment）
| segment | 路線 | 區間 | id |
|---------|------|------|----|
| `eizan_main` | 叡山本線 | 出町柳→八瀬比叡山口（8 站） | E01–E08 |
| `kurama_line` | 鞍馬線 | 宝ヶ池→鞍馬（10 站） | E06,E09–E17 |

**交會站**：宝ヶ池（E06，兩段共用同一 id、各自 km：本線 3.8 / 鞍馬 0.0）。出町柳→鞍馬的直通車在宝ヶ池切成 eizan_main + kurama_line 兩段。路段不重疊。

## 資料來源與爬取

- **里程**：日本維基百科「叡山電鉄叡山本線」「叡山電鉄鞍馬線」駅一覧（営業キロ）。`build_topology.py` 內嵌。

navitime は 2026-12 から接続不可（403）のため、**駅探**（共用工具 `tools/ekitan.py`）に移行。
`timetable.py` は lineId を渡すだけ：17000 叡山本線、17100 鞍馬線。
- `ekitan.load_days()` が raw を読み、**重複列車の統合**（直通車は複数路線に載る）、站名の異体字
  （ケ/ヶ・竜/龍）を拓樸の表記に戻す処理、**途中で種別が変わる列車の分割**（各駅の方向頁の
  `data-tr-type` で変更駅を特定し `direct_to`/`direct_at` を付与）を行う。
- `no` は実際の列車番号（同じ番号が複数あれば `|始発駅` を付加、前端は `|` より前だけ表示）。
- 駅探の平日/休日頁は**代表日 1 日分**。毎日同じダイヤの私鉄では問題ないが、特定日だけの臨時列車は
  代表日に走るものしか入らない。

**執行**:
```
py data/Japan/Eizan/script/timetable.py
py data/Japan/Eizan/script/convert_timetable.py
py tools/validate_system.py data/Japan/Eizan --timetable-sample 0
```

## 注意事項
- 全車種皆為「普通」（駅探未細分観光列車きらら等）。
- 站名 `茶山・京都芸術大学`、`宝ヶ池`（小ヶ）與駅探一致，已用全站覆蓋檢查確認。
