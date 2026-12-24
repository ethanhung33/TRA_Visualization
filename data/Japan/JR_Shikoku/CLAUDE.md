# CLAUDE.md — 四国旅客鉄道 (JR 四國)

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`／**data_fetch_strategy**: `WEEKEND_FILE`（weekday / holiday）
- **view_type**: 全 `LINEAR`；10 個 preset（`build_setting.py::PRESETS`）
- 規模：10 segment、261 站；每天約 890–910 班

## 資料源：駅探 ekitan.com

端點與欄位見 `data/Japan/JR_Central/CLAUDE.md`，爬取與轉換都在 `tools/ekitan.py`。
lineId 由四國地區頁（`/timetable/railway/area/8`）以路線名查出。

```
py data/Japan/JR_Shikoku/script/build_topology.py     # 維基 → topology.json
py data/Japan/JR_Shikoku/script/timetable.py          # 駅探 → raw_timetable.json、raw_dates.json（約 75 分鐘，可接續）
py data/Japan/JR_Shikoku/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/JR_Shikoku/script/build_setting.py      # → setting.json
py tools/validate_system.py data/Japan/JR_Shikoku --timetable-sample 0
```

## 特殊處理

- **予讃線** 向井原–伊予大洲：`yosan` 走內子（含內子線），`yosan_sea` 走伊予長浜。里程取「內子經由」。
- **本四備讃線**：`seto_ohashi` 児島–宇多津、`seto_sakaide` 児島–坂出（マリンライナー、サンライズ瀬戸 不經宇多津站）。
- **予土線** 從窪川起算；窪川–若井 屬土佐くろしお鉄道，但列車都從窪川發車。
- **しおかぜ＋いしづち**：於宇多津／多度津併結，いしづち 只留獨走段（`SUB_TYPES`）。
  繁忙期（如年末）不併結，いしづち 改以 9000 號段車號單獨行駛高松–宇多津／多度津，由行駛日區分。
- **is_other**：JR西日本（児島以北）、土佐くろしお鉄道（後免–奈半利、窪川–宿毛）。
  サンライズ瀬戸 到東京的全程一併標為 JR西日本。
- 津島ノ宮、田井ノ浜 是夏季臨時站，冬季沒有列車。
- 「徳島バス」是牟岐線 阿南–阿波海南 與 JR 共同經營的巴士，JR 車票可搭。
- **示意路網圖**：`json/schematic_spec.json` 手寫版面。
