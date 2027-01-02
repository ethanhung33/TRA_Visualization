# CLAUDE.md — 西日本旅客鉄道 (JR West)

## 基本資訊

- **calendar_type**: `WEEKDAY_BITMAP`
- **view_type**: 主要 `LINEAR`，大阪環状線為 `CIRCULAR`
- **時刻表策略**: `WEEKEND_FILE`（weekday / holiday 兩個固定檔）

## 路線結構

JR 西日本路網廣大，涵蓋東海道・山陽本線、山陰本線、紀勢本線等幹線及數十條支線。設有 `osaka_circular` view（大阪環状線 CIRCULAR 類型）。

智頭急行線（上郡–智頭）屬外部路網，在 `convert_jrwest.py` 中以 `OTHER_LINES` 字典臨時注入路線圖，輸出的 segment 會含 `is_other: true` 與 `system_path` 欄位。

## 時刻表爬取

資料源為駅探（共用 `tools/ekitan.py`），依序執行：

```
py data/Japan/JR_West/script/timetable.py            # 約 10 小時 → raw_timetable.json、raw_extra.json ＋逐日掃描 raw_dates.json、raw_extra_dates.json
py data/Japan/JR_West/script/convert_timetable.py    # → timetable_weekday/holiday.json
py data/Japan/JR_West/script/patch_ir_through.py     # 補 IR／のと鉄道 區間與北陸觀光列車
```

- `raw_extra.json`：他社列車跑在拓樸內的短區間（門司–小倉 的 JR 九州、清音–総社 的井原鉄道）；`timetable.py --extra-only` 只重抓這份。
- `convert_timetable.py` 整理駅探資料（合併跨線重複、換車次切段、環狀線多圈重疊、併結推算、運転日解析），
  再呼叫 `convert_jrwest.py` 派段。併結駅探沒有標示，以「連續 3 個以上站間時刻完全相同」推算。
- `data_new.json` 是 2026 上半年的舊原始資料，現在只用來查「換車次的車站」；刪掉仍可轉換，但部分直通車無法切段。
- 逐日掃描（`--dates-only` 只重做這步，約 5 小時，中斷後三天內重跑會接續）涵蓋到 `ekitan.PUBLISHED_UNTIL`，
  臨時列車與年末假日班表以 `dates`／`exclude_dates` 表示；國定假日依 `holiday_calendar` 讀休日檔。
- `convert_timetable.py` 對每種「當天行駛組合」各推算一次併結/換號再合併（約 3 分鐘，4 個行程）。
- 美祢線代行巴士：官方時刻表只公布到 2026-12-31（1 月起改時刻），之後需重抓。
- サンダーバード（湖西線）、やくも・サンライズ出雲（伯耆大山）等中途不停站的車，經由路線寫在 `convert_jrwest.py::VIA_ROUTES`。

## 特殊邏輯

### 大阪環状線 × 大和路線拓樸修補

大阪環状線（`osaka_loop_line`）與大和路線（`yamatoji_line`）在「今宮」站連通，但停靠清單中不一定有今宮。當偵測到相鄰兩站分屬這兩條線時，自動插入「今宮」通過站，依里程比例插值時間（`KM_MAP`）。

### 直通運轉配對

原始資料含 `直通運転` 欄位記錄接續車次號碼。轉換時逐一尋找接續車次，比對首末站是否相符，相符則在雙方的 `coupled_with` 中記錄 `action: "direct"` 與交會站 ID。

### 不規則日期解析 (`parse_japanese_dates`)

部分班次的運行日為日文字串（如「5月3日・4日・5日」或「6月1日～6月30日」），透過正規表示式解析月份與日期範圍，轉換為 `YYYY-MM-DD` 陣列。

### 空間分群防重複

同一 `no`（車次號碼）＋同一 `op_type` 的多段停靠（因多路線頁面重複）以「空間連通性」分群：車站集合有交集的 chunks 合併為同一班車，避免同班車被切成多個物件輸出。

### 輸出格式擴充

平日/假日分流依 `_is_wd`/`_is_we` 旗標判斷；irregular 班次保留 `dates` 陣列，其餘班次刪除。`coupled_with` 若為空陣列則刪除。

### 他社直通（`add_through`）

駅探的整班車資料含他社區間，但派段只認得本系統的站。`add_through` 把首尾落在拓樸外的部分補成 `is_other` 段，
公司由站名判斷（`operators()`：已收錄的系統讀拓樸，其餘手寫），一段跨兩家時由 `split_operators` 切開。
目前有 JR四國、九州、東海、東日本、京都丹後、福井幸福、愛之風富山、智頭、錦川、井原、若桜、伊勢。

### 七尾線的 IR／のと鉄道 區間（`patch_ir_through.py`）

駅探轉出的班次只派到 JR 區間：七尾線列車在津幡斷掉，特急能登かがり火（金沢發著、津幡不停）
看起來從羽咋出發；のと鉄道直通車也看不到穴水側。`convert_jrwest.py` 之後執行
`py data/Japan/JR_West/script/patch_ir_through.py [--fetch]`：用駅探的七尾線各站清單
（`raw/raw_nanao_ekitan.json`）以「車次＋共同站時刻」配對，把 金沢–津幡 包成
`IRいしかわ鉄道`、和倉温泉–穴水 包成 `のと鉄道` 的 is_other 段。
只掃 IR 各站不夠：上行能登かがり火在 IR 區間只停終點金沢，不會出現在任何 IR 站的發車清單。

### 北陸支線的現行觀光列車（`patch_ir_through.py::append_tourist`）

`convert_timetable.py` 會略過 花嫁のれん・べるもんた，
由 patch 腳本另從駅探（七尾線 `raw_nanao_ekitan.json`、城端・氷見線 `raw_johana_himi_ekitan.json`，`--fetch` 重爬）
取**非普通/能登かがり火**的班次，換成本系統站 id 與既有 type 標籤（`TOURIST_LABEL`），行駛日取自逐日掃描（`raw_*_dates.json`），以 irregular＋dates
加進兩個檔，標 `source: "ekitan"`（重跑先移除再加）。顏色在 setting.json 的「觀光」分組。
直通城端線與氷見線的べるもんた 在高岡換車次（例：8362D→8561D），兩線的頁面各列一次全程；`split_by_line` 讓各車次只留自己那條線，以 `coupled_with` direct 相接。

### 瀬戸大橋アンパンマントロッコ（`script/tourist_trains.json`）

駅探沒有列，手寫岡山–児島 區間；`patch_ir_through.py` 最後會呼叫 `tools/tourist_trains.py` 加進班表。
JR 四國有同號的另一份（見 `data/Japan/JR_Shikoku/CLAUDE.md`），兩邊要一起改。
