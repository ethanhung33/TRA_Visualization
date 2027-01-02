# CLAUDE.md — しなの鉄道（信濃鐵道）

北陸新幹線開業時由 JR 東日本 信越本線移管的第三セクター。`WEEKEND_FILE` + `WEEKDAY_BITMAP`（含 `holiday_calendar` 國定假日）。

| segment | 區間 |
|---|---|
| `shinano_line` | しなの鉄道線 軽井沢–篠ノ井 65.1 km |
| `shinetsu_line` | JR 信越本線 篠ノ井–長野 9.3 km（しなの鉄道的車直通） |
| `kita_shinano_line` | 北しなの線 長野–妙高高原 37.3 km |

## 執行

```
py data/Japan/Shinano_Railway/script/build_topology.py     # 維基駅一覧 → topology.json（tools/wiki_topology.py）
py data/Japan/Shinano_Railway/script/timetable.py          # 駅探 → raw_timetable.json＋raw_dates.json（tools/ekitan.py，每頁 2 秒，約 30 分鐘）
py data/Japan/Shinano_Railway/script/convert_timetable.py  # → timetable_weekday/holiday.json
py data/Japan/Shinano_Railway/script/build_setting.py      # → setting.json（依實際種別配色）
py tools/validate_system.py data/Japan/Shinano_Railway --timetable-sample 0
```

資料源與轉換規則（tx=列車番号、逐日掃描的行駛日）見 `data/Japan/JR_Central/CLAUDE.md`。

## 注意

- **篠ノ井–長野 是 JR 的路線**：幾乎所有列車都開到長野、北しなの線也從長野起算，所以保留成獨立路段。這段只有しなの鉄道的車，
  JR 自己的車（篠ノ井線、特急しなの）在 `JR_East`、`JR_Central`。
- **種別**：駅探對有愛稱的車只寫愛稱，共用工具會當成特急。しなの鉄道沒有特急，`convert_timetable.py::label` 依 JR 官方時刻表改成
  「快速＋愛稱」（みょうこうスキー号 是普通）。
- **しなのサンセット** 長野→上田 直達，兩站不在同一路段：靠 `ekitan.convert()` 保留、`PassInterpolator` 經 篠ノ井 補路徑。
- **直通他社 (is_other)**：飯山線（豊野 以北，JR 東日本）的車跑 長野–豊野，也畫在北しなの線上。
- 已知缺漏：臨時快速「おいこっと」長野發車後第一個停靠站在飯山線上，豊野 沒列在資料裡，因此這裡沒有這班車（JR_East 有）。
- 觀光列車「ろくもん」駅探沒有列，依官網（`rokumon/plan/plan05/`，運行日曆是圖片）與手冊手寫在 `script/tourist_trains.json`（`tools/tourist_trains.py`），到 2027-03-29；3/13 改正後要核對時刻。
  姨捨ナイトクルーズ 的 篠ノ井、聖高原 時刻是推估。「冬の信州利き酒プラン」（2027-01-31、02-27）官方兩處的到站時刻不同（15:53／16:24），沒有收錄。
- JR 東日本的轉換腳本會讀這裡的拓樸；改站名後要重轉。
