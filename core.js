// ==========================================
// 不碰畫面的共用邏輯：讀班表、組合系統合併、轉乘搜尋
//   index.html 在 main.js 之前載入；transfer_worker.js 以 importScripts 載入同一份。
//   這裡用到的 topology / settings / timetable / holidaySet 由載入它的一方宣告，不可碰 document。
// ==========================================

// 一次要讀幾十家公司的檔案時，小型伺服器（py -m http.server）會拒絕部分連線 → 隔一下再試
async function fetchFile(url, options) {
    for (let wait = 200; ; wait *= 2) {
        try { return await fetch(url, options); } catch (e) {
            if (wait > 1600) throw e;
            await new Promise(ok => setTimeout(ok, wait * (1 + Math.random())));
        }
    }
}

// 讀一份班表（.bin 由 tools/pack_timetable.py 從同名的 JSON 壓成；JSON 只留在本機，不在網站上）
async function loadTimetable(url) {
    // 本機開發：重轉了 JSON 但還沒重壓時，讀較新的 JSON
    const jsonUrl = url.replace(/\.bin$/, '.json');
    const isLocal = ['localhost', '127.0.0.1'].includes(location.hostname);
    const [res, json] = await Promise.all([
        fetchFile(url, { cache: 'no-cache' }),
        isLocal ? fetchFile(jsonUrl, { method: 'HEAD', cache: 'no-store' }) : null,
    ]);
    const time = (r) => Date.parse(r.headers.get('Last-Modified'));
    if (json && json.ok && !(res.ok && time(res) >= time(json))) {
        console.warn(`${jsonUrl} 比 .bin 新，先讀 JSON；上線前要執行 py tools/pack_timetable.py`);
        return (await fetchFile(jsonUrl, { cache: 'no-cache' })).json();
    }
    if (!res.ok) throw new Error(`找不到檔案: ${url}`);
    const stream = res.body.pipeThrough(new DecompressionStream('gzip'));
    return unpackTimetable(new Uint8Array(await new Response(stream).arrayBuffer()));
}

// .bin → 與 JSON 相同的車次陣列；格式說明見 tools/pack_timetable.py 檔頭
function unpackTimetable(bytes) {
    // 一條 varint 資料流的讀取器
    const reader = (pos) => () => {
        let b = bytes[pos++], n = b & 127;
        for (let shift = 7; b > 127; shift += 7) n |= ((b = bytes[pos++]) & 127) << shift;
        return n;
    };
    let pos = 4;
    const size = () => {
        let b, n = 0, shift = 0;
        do { b = bytes[pos++]; n |= (b & 127) << shift; shift += 7; } while (b > 127);
        return n;
    };
    if (String.fromCharCode(...bytes.subarray(0, 4)) !== 'TTB1') throw new Error('不是班表檔');
    const tableSize = size();
    const { shapes, values, stations } = JSON.parse(new TextDecoder().decode(bytes.subarray(pos, pos += tableSize)));
    const count = size();
    const [headAt, sAt, runAt, dwellAt, vAt] = [0, 1, 2, 3, 4].map(() => {
        const length = size();
        pos += length;
        return pos - length;
    });
    if (pos !== bytes.length) throw new Error('班表檔不完整');
    const head = reader(headAt), nextS = reader(sAt), nextRun = reader(runAt), nextDwell = reader(dwellAt);
    let vPos = vAt;

    const signed = (n) => (n >>> 1) ^ -(n & 1);
    const ticks = (n) => n & 1 ? signed(n >>> 1) : signed(n >>> 1) * 100;   // 單位 0.01 分
    // 陣列、物件每班各給一份：後面的整理會就地修改
    const copy = (v) => Array.isArray(v) ? v.map(copy)
        : v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, copy(x)])) : v;
    const fields = () => {
        const obj = {};
        for (const key of shapes[head()]) {
            const value = values[head()];
            obj[key] = typeof value === 'object' ? copy(value) : value;
        }
        return obj;
    };

    const trains = new Array(count);
    for (let i = 0; i < count; i++) {
        const train = fields();
        const segments = new Array(head());
        let clock = 0;
        for (let j = 0; j < segments.length; j++) {
            const seg = fields(), n = head();
            const s = new Array(n), t = new Array(n * 2), v = new Array(n);
            for (let k = 0, id = 0; k < n; k++) {
                s[k] = stations[id += signed(nextS())];
                t[k * 2] = (clock += ticks(nextRun())) / 100;
                t[k * 2 + 1] = (clock += ticks(nextDwell())) / 100;
                v[k] = bytes[vPos++];
            }
            seg.s = s; seg.t = t; seg.v = v;
            segments[j] = seg;
        }
        train.segments = segments;
        trains[i] = train;
    }
    return trains;
}

// 抓單一系統某天的原始班表（已依日期過濾 irregular / exclude_dates / 有效期間，未做縫合）。
// 回傳 { today, yest }：yest 為前一天的檔（抓不到為 null），供跨夜殘影使用。
// withYest = false：不需要前一天的跨夜車時省下一次讀取與解析；給函式＝前一天只要符合的車
async function fetchSystemDay(sysPath, sset, dateOrType, holidays = holidaySet, withYest = true) {
        let dirc_path = sysPath + "json/"; 
        let todayFileUrl = '';
        let yestFileUrl = '';

        let targetDateStr = ""; 
        let targetYestStr = "";

        // ------------------------------------------
        // 0. 根據策略，決定「今天」與「昨天」的檔案路徑
        // ------------------------------------------
        if (sset.data_fetch_strategy === "SINGLE_FILE") {
            // 🚃 情境 4 (觀光單一班表，如嵐山小火車)：全年共用一份 timetable_all
            // 由 available_dates.json 限定可選營運日（公休日於月曆中反灰）。
            targetDateStr = dateOrType;
            todayFileUrl = `${dirc_path}timetable/timetable_all.bin`;
            yestFileUrl = todayFileUrl; // 同一份，由下面的日期過濾分出今天與昨天
            const yestObj = new Date(dateOrType);
            yestObj.setDate(yestObj.getDate() - 1);
            targetYestStr = `${yestObj.getFullYear()}-${String(yestObj.getMonth() + 1).padStart(2, '0')}-${String(yestObj.getDate()).padStart(2, '0')}`;
        } else if (sset.data_fetch_strategy === "DAILY_FILE") {
            // 🚄 情境 2 (台鐵/高鐵)：每日獨立檔案
            targetDateStr = dateOrType;
            let formattedDate = dateOrType.replace(/-/g, '');
            todayFileUrl = `${dirc_path}timetable/timetable_${formattedDate}.bin`;

            let yestObj = new Date(dateOrType);
            yestObj.setDate(yestObj.getDate() - 1); 
            targetYestStr = `${yestObj.getFullYear()}-${String(yestObj.getMonth() + 1).padStart(2, '0')}-${String(yestObj.getDate()).padStart(2, '0')}`;
            yestFileUrl = `${dirc_path}timetable/timetable_${targetYestStr.replace(/-/g, '')}.bin`;
            
        } else if (sset.data_fetch_strategy === "WEEKEND_FILE") {
            // 情境 1 & 3 都是讀取平假日檔案，但來源參數不同
            
            let todayType = "";
            let yestType = "";

            if (sset.calendar_type === "WEEKDAY_BITMAP") {
                // 🚅 情境 3 (新幹線)：用日期推算平假日
                targetDateStr = dateOrType;
                let todayObj = new Date(dateOrType);
                // 國定假日（sset.holiday_calendar 指定的清單）也讀休日檔
                const isHoliday = (d, s) => d.getDay() === 0 || d.getDay() === 6 || holidays.has(s);
                let isTodayWeekend = isHoliday(todayObj, targetDateStr);
                todayType = isTodayWeekend ? 'holiday' : 'weekday';

                let yestObj = new Date(todayObj);
                yestObj.setDate(yestObj.getDate() - 1);
                targetYestStr = `${yestObj.getFullYear()}-${String(yestObj.getMonth() + 1).padStart(2, '0')}-${String(yestObj.getDate()).padStart(2, '0')}`;
                let isYestWeekend = isHoliday(yestObj, targetYestStr);
                yestType = isYestWeekend ? 'holiday' : 'weekday';

            } else {
                // 🚃 情境 1 (私鐵)：直接傳入 weekday 或 holiday
                todayType = dateOrType;
                yestType = dateOrType; // 私鐵殘影借用同一份推算
            }

            todayFileUrl = `${dirc_path}timetable/timetable_${todayType}.bin`;
            yestFileUrl = `${dirc_path}timetable/timetable_${yestType}.bin`;
        }

    const sameFile = yestFileUrl === todayFileUrl;
    const yestPromise = sameFile || !withYest ? null : loadTimetable(yestFileUrl).catch(() => null);
    // service_calendar（選用）：行駛日很零散、數量又多的系統，各車次以 service 指向共用的行駛日表
    //   {start: 'YYYY-MM-DD', patterns: ['f3…']}：每個十六進位字代表 4 天，最早的一天是最低位元
    const servicePromise = sset.service_calendar
        ? fetchFile(dirc_path + sset.service_calendar, { cache: 'no-cache' }).then(r => {
            if (!r.ok) throw new Error(`找不到檔案: ${dirc_path}${sset.service_calendar}`);
            return r.json();
        }) : null;
    const all = await loadTimetable(todayFileUrl);
    const services = await servicePromise;
    const runsOn = (service, dateStr) => {
        const day = Math.round((Date.parse(dateStr) - Date.parse(services.start)) / 86400000);
        return day >= 0 && (parseInt(services.patterns[service][day >> 2] || '0', 16) >> (day & 3) & 1) === 1;
    };

    // WEEKEND_FILE / SINGLE_FILE + WEEKDAY_BITMAP：依實際日期過濾不開的車
    const dayFilter = (dateStr) => (train) => {
        if (services && train.service !== undefined && !runsOn(train.service, dateStr)) return false;
        // 休日檔裡週六與假日班表不同的車（都電）：落在週六的國定假日跑假日班表
        if (train.day_kind) {
            const saturday = new Date(dateStr).getDay() === 6 && !holidays.has(dateStr);
            if ((train.day_kind === "saturday") !== saturday) return false;
        }
        // 平日、假日還要再細分的（高雄捷運的週五、週日）：1～7＝星期一～日，8＝國定假日
        if (train.service_days &&
            !train.service_days.includes(holidays.has(dateStr) ? 8 : new Date(dateStr).getDay() || 7)) return false;
        if (train.operation === "irregular") {
            return Array.isArray(train.dates) && train.dates.includes(dateStr);
        }
        if (Array.isArray(train.exclude_dates) && train.exclude_dates.includes(dateStr)) return false;
        if (train.valid_from && dateStr < train.valid_from) return false;
        if (train.valid_until && dateStr > train.valid_until) return false;
        return true;
    };
    const useFilter = sset.calendar_type === "WEEKDAY_BITMAP" &&
        (sset.data_fetch_strategy === "WEEKEND_FILE" || sset.data_fetch_strategy === "SINGLE_FILE");

    const today = useFilter ? all.filter(dayFilter(targetDateStr)) : all;

    let yest = null;
    const wanted = typeof withYest === 'function' ? withYest : () => true;
    if (withYest) try {
        if (sameFile) {
            // 複製一份乾淨的；先過濾再複製，不必把整份大檔案解析兩次
            yest = JSON.parse(JSON.stringify((useFilter ? all.filter(dayFilter(targetYestStr)) : all).filter(wanted)));
        } else {
            yest = await yestPromise;
        }
        if (yest && useFilter && !sameFile) yest = yest.filter(dayFilter(targetYestStr));
        if (yest && !sameFile) yest = yest.filter(wanted);
    } catch (e) {
        yest = null;
    }
    return { today, yest };
}

// ==========================================
// 🧩 組合系統（settings.compose）：把多個營運商系統拼成一張運行圖
//   setting.json：
//     "compose": [{"path": "data/Japan/IR_Ishikawa/"},
//                 {"path": "data/Japan/JR_West/", "segments": ["nanao_line"]}],
//     "station_links": {"JRW_Nanao_1": "IR_016", ...}   // 成員站 id → 合併後的站 id
//   - segment id 加上成員前綴「成員目錄名/原 id」（view_presets 以此引用）
//   - 不在 segments 白名單內的段改成 is_other（只列在底部面板）
//   - 同一班直通車在兩邊各有一份（各自把對方區間當 is_other）→ 以「車次＋同站同時刻」合併；
//     兩邊車次不同的（近鉄↔阪神）則看他社區間裡有沒有兩站以上的時刻對得上
//   - prefix_ids：站 id 加前綴「成員目錄名/原 id」（不同公司的站碼會重複），station_links 也用加了前綴的 id。
//     全國路網圖選線臨時產生的組合用這個模式（NetworkMap.applyNetworkPath）
// ==========================================
let composeMembers = [];

async function setupComposite(cset) {
    composeMembers = [];
    const links = cset.station_links || {};
    const segments = [];
    const holidayFiles = new Map();
    const getHolidays = (url) => {
        if (!holidayFiles.has(url)) holidayFiles.set(url, fetchFile(url, { cache: 'no-cache' })
            .then(async r => new Set(r.ok ? await r.json() : [])).catch(() => new Set()));
        return holidayFiles.get(url);
    };
    const loaded = await Promise.all(cset.compose.map(async c => {
        const path = c.path.endsWith('/') ? c.path : c.path + '/';
        const [mset, mtopo] = await Promise.all(['setting', 'topology'].map(async f =>
            (await fetchFile(`${path}json/${f}.json`, { cache: 'no-cache' })).json()));
        // 成員要用自己的假日清單：近鉄、南海年末年始跑土休日班表，新幹線則不分假日檔
        const holidays = mset.calendar_type !== 'WEEKDAY_BITMAP' ? holidaySet
            : mset.holiday_calendar ? await getHolidays(mset.holiday_calendar) : new Set();
        return { c, path, mset, mtopo, holidays };
    }));
    // compose_main（選用）：組合自己沒寫的顯示設定，沿用這個成員的
    const main = loaded.find(x => x.c.path === cset.compose_main);
    if (main) for (const k of ['time_stretch_ratio', 'timezone_offset']) {
        if (cset[k] === undefined && main.mset[k] !== undefined) cset[k] = main.mset[k];
    }
    const taken = new Set(Object.values(cset.train_color || {}).flatMap(g => Object.keys(g)));
    for (const { c, path, mset, mtopo, holidays } of loaded) {
        const key = path.split('/').filter(Boolean).pop();
        const names = new Map(mtopo.segments.flatMap(seg => seg.stations.map(st => [st.id, st.name])));
        // 成員的站 id → 組合後的站 id（不在成員拓樸的他社站名維持原樣）
        const prefixed = new Map();     // 先組好，同一站的字串全部班次共用
        if (cset.prefix_ids) names.forEach((_, id) => prefixed.set(id, links[`${key}/${id}`] || `${key}/${id}`));
        const sid = cset.prefix_ids ? (id) => prefixed.get(id) || id : (id) => links[id] || id;
        // segments 白名單：字串＝整段；{id, start, end}＝只取該區間（站名），區間外當 is_other
        const keep = c.segments ? new Map(c.segments.map(x => typeof x === 'string' ? [x, null] : [x.id, x])) : null;
        const trim = {};    // 原 segment id → 區間內的原站 id 集合
        for (const seg of mtopo.segments) {
            if (keep && !keep.has(seg.id)) continue;
            let stations = seg.stations;
            const tr = keep && keep.get(seg.id);
            if (tr) {
                const names = stations.map(st => st.name);
                const i = names.indexOf(tr.start), j = names.indexOf(tr.end);
                if (i >= 0 && j >= 0) {
                    stations = stations.slice(Math.min(i, j), Math.max(i, j) + 1);
                    trim[seg.id] = new Set(stations.map(st => st.id));
                }
            }
            segments.push({
                ...seg,
                id: `${key}/${seg.id}`,
                // station_names：與別家的站同名、但不是同一站的，改用分得出來的站名（高鐵臺中）
                stations: stations.map(st => ({ ...st, id: sid(st.id), name: cset.station_names?.[sid(st.id)] || st.name })),
                ...(c.map_style ? { map_style: c.map_style } : {}),
                ...(c.map_color ? { map_color: c.map_color } : {}),
            });
        }
        composeMembers.push({ key, path, settings: mset, keep, trim, holidays, names, sid, prefixed: !!cset.prefix_ids, name: mset.system_name || key });

        if (mset.through_color) cset.through_color = { ...mset.through_color, ...(cset.through_color || {}) };
        // 車種顏色：組合系統沒寫的種別沿用成員的設定
        //   組合一律用分組格式；扁平格式的成員（如新幹線系統）整組放在以成員名稱命名的分組下
        if (mset.train_color) {
            cset.train_color = cset.train_color || {};
            const flat = Object.values(mset.train_color).some(Array.isArray);
            const groups = flat ? { [mset.system_name || key]: mset.train_color } : mset.train_color;
            // compose 成員的 line_width：該成員所有車種加粗（顏色陣列第三個值＝線寬，見 drawTrains）
            const widen = (arr) => c.line_width ? [arr[0], arr[1], c.line_width] : arr;
            for (const [g, v] of Object.entries(groups)) {
                // 別的成員已經有的種別（各家私鐵都有「普通」）不重複列，否則同一車種會有兩個按鈕
                const w = Object.fromEntries(Object.entries(v).filter(([k]) => !taken.has(k)).map(([k, arr]) => [k, widen(arr)]));
                if (!Object.keys(w).length) continue;
                Object.keys(w).forEach(k => taken.add(k));
                cset.train_color[g] = { ...w, ...(cset.train_color[g] || {}) };
            }
        }
    }
    return { operator_id: cset.system_id, segments };
}

// 組合拓樸的「站名 → 經過該站的段」索引（依拓樸順序）：用來把成員的 is_other 段（他社區間）轉回可畫的段
function buildComposeIndex() {
    const idx = new Map();
    topology.segments.forEach(seg => {
        const byName = new Map(seg.stations.map(st => [plainName(st.name), st.id]));
        byName.forEach((_, name) => { if (idx.has(name)) idx.get(name).push({ id: seg.id, byName }); else idx.set(name, [{ id: seg.id, byName }]); });
    });
    return idx;
}

// 各公司對同一站的寫法不同（鳩ケ谷／鳩ヶ谷、瓢箪山／瓢簞山）→ 跨公司比對站名前先統一。只用於比對，不影響顯示
const plainName = (n) => n.replace(/ヶ/g, 'ケ').replace(/簞/g, '箪');

// 依序的車種名稱去掉相鄰重複的。每站都停的車各公司叫法不同（普通／各駅停車），視為同一種
const distinctTypes = (kinds, name = (k) => k) => {
    const plain = (k) => (name(k) === '普通' ? '各駅停車' : name(k));
    return kinds.filter((k, i) => i === 0 || plain(k) !== plain(kinds[i - 1]));
};

function adaptMemberTrains(trains, m, links, cidx, stationName) {
    const out = [];
    const nameOf = (sid) => stationName.get(sid) || m.names.get(m.prefixed ? sid.slice(m.key.length + 1) : sid) || sid;
    // 不在組合拓樸裡的站改用站名，面板才不會印出站碼
    const readable = (sid) => (stationName.has(sid) ? sid : nameOf(sid));
    for (const train of trains) {
        let own = 0;
        // 截取區間的段：切成區間內（可畫）與區間外（is_other）幾塊，交界站兩邊都保留
        if (Object.keys(m.trim || {}).length) {
            train.segments = (train.segments || []).flatMap(seg => {
                const set = !seg.is_other && m.trim[seg.id];
                if (!set) return [seg];
                const pieces = [];
                let i = 0;
                while (i < seg.s.length) {
                    const inside = set.has(seg.s[i]);
                    let j = i;
                    while (j + 1 < seg.s.length && set.has(seg.s[j + 1]) === inside) j++;
                    const lo = inside ? i : Math.max(0, i - 1);
                    const hi = inside ? j : Math.min(seg.s.length - 1, j + 1);
                    if (hi > lo) {
                        const piece = { ...seg, s: seg.s.slice(lo, hi + 1), t: seg.t.slice(2 * lo, 2 * hi + 2),
                                        v: (seg.v || []).slice(lo, hi + 1) };
                        if (!inside) Object.assign(piece, { is_other: true, system_name: m.name, system_path: m.path });
                        pieces.push(piece);
                    }
                    i = j + 1;
                }
                return pieces;
            });
        }
        for (const seg of train.segments || []) {
            seg.s = seg.s.map(m.sid);
            if (seg.is_other) {
                seg._foreign = seg.system_path || true;   // 真正的他社區間（直通車配對用），有別於下面白名單外的自家路段
                // 他社區間若整段都在組合拓樸的同一個 segment 上（如 JR 七尾線車的 IR 金沢–津幡），
                // 在組合視圖裡就能畫 → 轉成一般段
                const names = seg.s.map(sid => plainName(nameOf(sid)));
                const hit = (cidx.get(names[0]) || []).find(c => names.every(n => c.byName.has(n)));
                if (hit && names.length >= 2) {
                    seg.id = hit.id;
                    seg.s = names.map(n => hit.byName.get(n));
                    delete seg.is_other; delete seg.system_name; delete seg.system_path;
                    seg._converted = true;
                    own++;
                } else seg.s = seg.s.map(readable);
                continue;
            }
            if (m.keep && !m.keep.has(seg.id)) {
                seg.is_other = true;            // 白名單外的本系統段：只在面板列出
                seg.system_name = m.name;
                seg.system_path = m.path;
                seg.s = seg.s.map(readable);
                continue;
            }
            if (!seg._converted) seg.id = `${m.key}/${seg.id}`;
            own++;
        }
        if (!own) continue;
        if (m.prefixed) {
            // 主鍵加成員名才不會跨公司重複；不顯示車次的公司（車次是自編的）讓「|」之前留空
            const no = (x) => `${m.settings.show_train_id === false ? '|' : ''}${x}|${m.key}`;
            train.no = no(train.no);
            (train.coupled_with || []).forEach(c => { c.train_id = no(c.train_id); });
        }
        (train.coupled_with || []).forEach(c => { if (c.station_id !== undefined) c.station_id = m.sid(c.station_id); });
        train._member = m.key;
        out.push(train);
    }
    return out;
}

// 兩班車在相符的站（matched）之間是不是走同一條路：route（依序的站名）裡，首尾兩個相符站之間的站
// 要有八成以上也在對方車上。不要求全部，因為兩家的站名寫法可能不同（瓢箪山／瓢簞山）
function sameWay(route, matched, theirs) {
    const at = matched.map(n => route.indexOf(n));
    const between = route.slice(Math.min(...at), Math.max(...at) + 1);
    return between.filter(n => theirs.has(n)).length >= between.length * 0.8;
}

function mergeComposedTrains(lists, stationName) {
    // 站名一律換成編號再比對：同一個站名（plainName）編號相同。每班車每一站都要比，用字串會慢好幾倍
    const numbers = new Map(), bySid = new Map();
    const numberOf = (name) => {
        const plain = plainName(name);
        if (!numbers.has(plain)) numbers.set(plain, numbers.size);
        return numbers.get(plain);
    };
    const nameOf = (sid) => {
        let n = bySid.get(sid);
        if (n === undefined) bySid.set(sid, n = numberOf(stationName.get(sid) || sid));
        return n;
    };
    // 每班車的 (站名 → 時刻) 指紋，含 is_other 段；要比對時才算
    const stamps = (train) => {
        const m = new Map();
        for (const seg of train.segments) {
            seg.s.forEach((sid, i) => {
                const tt = seg.t[2 * i + 1] ?? seg.t[2 * i];
                if (typeof tt === 'number') m.set(nameOf(sid), tt);
            });
        }
        return m;
    };
    const groups = new Map();
    const items = [];
    for (const list of lists) {
        for (const train of list) {
            const base = String(train.no).split('|')[0] || train.no;
            if (!groups.has(base)) groups.set(base, []);
            const it = { train, get st() { return this._st || (this._st = stamps(train)); } };
            items.push(it);
            groups.get(base).push(it);
        }
    }
    // 同車次的兩筆是不是同一班車。只有一站時刻相同時，那站必須是兩邊的起訖站（在邊界站換公司）；兩站以上時，
    // 中間要走同一條路，且碰到某一方的起訖站（各家的紀錄總是在交界附近開始或結束）。
    // 不同公司的車次會重複，只看時刻會誤認（大江戸線與總武線的 615B，同時經過 代々木、新宿）
    const isEnd = (it, n) => {
        const names = [...it.st.keys()];
        return n === names[0] || n === names[names.length - 1];
    };
    const calls = (train, keep) => [...new Set(train.segments.flatMap(seg =>
        seg.s.map(nameOf).filter((n, i) => !seg.v || seg.v[i] !== 2 || keep.includes(n))))];
    const meets = (a, b) => {
        const same = [], theirs = b.st;
        a.st.forEach((tt, n) => { if (Math.abs(theirs.get(n) - tt) <= 1) same.push(n); });
        if (same.length === 1) return isEnd(a, same[0]) && isEnd(b, same[0]);
        // 一方可能只列停靠站、另一方連通過站都有 → 只比停靠站，任一方的都在對方車上即可
        return same.length > 1 && same.some(n => isEnd(a, n) || isEnd(b, n)) &&
            (sameWay(calls(a.train, same), same, b.st) || sameWay(calls(b.train, same), same, a.st));
    };
    const clusters = [];
    // through: false＝沒有跨公司直通車，同號只是巧合
    if (settings.through === false) for (const it of items) clusters.push([it]);
    else for (const items of groups.values()) {
        const found = [];
        for (const it of items) {
            const hit = found.find(cl => cl.some(o => o.train._member !== it.train._member && meets(it, o)));
            if (hit) hit.push(it); else found.push([it]);
        }
        for (const cl of found) clusters.push(cl);
    }
    if (settings.through !== false) joinByForeignStops(items, clusters, nameOf, numberOf);

    const out = [];
    const alias = new Map();   // 被併掉的主鍵 → 留下的主鍵
    {
        for (const cl of clusters) {
            if (cl.length === 1) { out.push(cl[0].train); continue; }
            const base = cl[0].train;
            cl.slice(1).forEach(o => alias.set(String(o.train.no), String(base.no)));
            base._nos = cl.map(o => String(o.train.no));     // 載入的公司不同時留下的主鍵也不同，跨份班表認車用
            // 各家的車種名稱不同（京急的特急進了都営是各駅停車）→ 各區間記自己的車種，依行駛順序把 [種別, 公司簡稱] 列在 _types。
            // 頭尾同名、只有中間那家不同的不算換車種（サンライズ瀬戸・出雲 併結區間的記法）
            const start = (o) => Math.min(...o.train.segments.filter(s => !s.is_other).map(s => s.t[1]));
            const company = (o) => {
                const m = composeMembers.find(x => x.key === o.train._member);
                return m ? m.settings.short_name || m.name : o.train._member;
            };
            const kinds = distinctTypes([...cl].sort((a, b) => start(a) - start(b)).map(o => [o.train.type, company(o)]), k => k[0]);
            // 班表裡已有整趟的種別（tools/through_types.py，含沒載入的公司）→ 用最完整的那份
            const told = cl.map(o => o.train._types || []).sort((a, b) => b.length - a.length)[0];
            if (told.length || kinds[0][0] !== kinds[kinds.length - 1][0]) {
                // 一家代列的他社區間（_foreign）以那家自己的種別為準；那家途中換種別而有兩筆時，取時刻有重疊的那筆
                const clock = (s) => s.t.filter(x => typeof x === 'number');
                const overlap = (o, s) => {
                    const ts = clock(s), lo = Math.min(...ts), hi = Math.max(...ts);
                    return Math.max(0, ...o.train.segments.filter(k => !k.is_other && !k._foreign).map(k =>
                        Math.min(hi, Math.max(...clock(k))) - Math.max(lo, Math.min(...clock(k)))));
                };
                cl.forEach(o => o.train.segments.forEach(s => {
                    if (s.is_other) return;
                    const theirs = typeof s._foreign !== 'string' ? [] : cl.filter(x => s._foreign.endsWith(`/${x.train._member}/`))
                        .map(x => [overlap(x, s), x]).sort((x, y) => y[0] - x[0]);
                    s._type = (theirs.length ? theirs[0][1] : o).train.type;
                }));
                base._types = told.length ? told : kinds;
            }
            const couples = cl.flatMap(o => o.train.coupled_with || []);
            if (couples.length) base.coupled_with = couples;
            // 同一區間兩個成員各有一份（一份是自己的段、一份是對方 is_other 轉來的）→ 只留站較完整者
            const ownSegs = [];
            cl.flatMap(o => o.train.segments.filter(s => !s.is_other))
                .sort((a, b) => b.s.length - a.s.length)
                .forEach(s => {
                    // 不比 segment id：同一段鐵軌可能在兩個成員各有一份拓樸（七尾–和倉温泉 在
                    // JR 七尾線與のと鉄道都有），站已被涵蓋就是重複
                    // 站 id 只在路徑上換公司的站才統一，其餘以「同名且時刻相差 2 分內」認定是同一站
                    const time = (seg, i) => seg.t[2 * i + 1] ?? seg.t[2 * i];
                    const dup = ownSegs.some(k => s.s.every((x, i) => k.s.includes(x) ||
                        k.s.some((y, j) => nameOf(y) === nameOf(x) && Math.abs(time(k, j) - time(s, i)) <= 2)));
                    if (!dup) ownSegs.push(s);
                });
            const covered = new Set(ownSegs.flatMap(s => s.s.map(nameOf)));
            const others = [];
            // 他社區間只留還沒有任何成員畫出的部分（兩端各保留一站當交界）；
            // 自家被略過的路段比對方記的他社區間詳細，優先採用
            // 他社區間的那家若有自己的一筆，以它為準（站名寫法可能不同，如 瓢箪山／瓢簞山）
            const inCluster = (path) => typeof path === 'string' && cl.some(o => path.endsWith(`/${o.train._member}/`));
            cl.flatMap(o => o.train.segments.filter(s => s.is_other && !inCluster(s._foreign)))
                .sort((a, b) => !!a._foreign - !!b._foreign || b.s.length - a.s.length)
                .forEach(s => {
                    const todo = s.s.map(sid => !covered.has(nameOf(sid)));
                    for (let i = 0; i < todo.length; i++) {
                        if (!todo[i]) continue;
                        let j = i;
                        while (todo[j + 1]) j++;
                        const lo = Math.max(i - 1, 0), hi = Math.min(j + 1, todo.length - 1);
                        others.push(hi - lo + 1 === todo.length ? s : { ...s, s: s.s.slice(lo, hi + 1),
                            t: s.t.slice(2 * lo, 2 * hi + 2), v: (s.v || []).slice(lo, hi + 1) });
                        i = j;
                    }
                    s.s.forEach(sid => covered.add(nameOf(sid)));
                });
            // 依首站時刻排序，讓 stitchTrainSegments 能把相鄰段接起來
            const first = (s) => s.t.find(x => typeof x === 'number') ?? 0;
            base.segments = [...ownSegs, ...others].sort((a, b) => first(a) - first(b));
            out.push(base);
        }
    }
    // 直通／併結的對象可能已併入別班，或不在這張圖裡
    const alive = new Set(out.map(t => String(t.no)));
    for (const train of out) {
        if (!train.coupled_with) continue;
        train.coupled_with.forEach(c => { c.train_id = alias.get(String(c.train_id)) || c.train_id; });
        train.coupled_with = train.coupled_with.filter(c => String(c.train_id) !== String(train.no) && alive.has(String(c.train_id)));
        if (!train.coupled_with.length) delete train.coupled_with;
    }
    // 不同成員的不同車可能同號 → 主鍵加成員名區分（顯示端只取 | 之前）
    const seen = new Set();
    for (const train of out) {
        if (seen.has(String(train.no))) train.no = `${train.no}|${train._member}`;
        seen.add(String(train.no));
    }
    return out;
}

// 直通車在兩家公司車次不同時（近鉄 1-10002 ＝ 阪神 KY…），以他社區間的停靠時刻配對：
// 該區間在對方班表裡有兩站以上、且過半的站時刻相同（±1 分）的車就是同一班，取對得上最多站的那班。
// 相符的站之間還要走同一條路（sameWay）：平行的別條線也會剛好同時停在兩個同名站
// （千代田線與三田線的 日比谷、大手町，前者中間還停 二重橋前）
// nameOf、numberOf：站 id、站名 → 站名編號（見 mergeComposedTrains）
function joinByForeignStops(items, clusters, nameOf, numberOf) {
    const clusterOf = new Map();
    clusters.forEach(cl => cl.forEach(it => clusterOf.set(it, cl)));
    const eachStop = (it, foreign, fn) => {
        for (const seg of it.train.segments) {
            if (foreign !== !!seg._foreign) continue;
            for (let i = 0; i < seg.s.length; i++) {
                if (seg.v && seg.v[i] === 2) continue;
                const tt = seg.t[2 * i + 1] ?? seg.t[2 * i];
                if (typeof tt === 'number') fn(nameOf(seg.s[i]), Math.round(tt), seg._foreign);
            }
        }
    };
    const keyOf = (n, tt) => n * 16384 + tt + 4096;      // 站名編號、分鐘 → 一個數字
    const through = items.filter(it => it.train.segments.some(seg => seg._foreign));     // 其他車沒有東西可配對
    const wanted = new Map();  // 他社區間提到的站名 → 有車停那裡的成員；其他站不必建索引
    through.forEach(it => eachStop(it, true, (n) => { if (!wanted.has(n)) wanted.set(n, []); }));
    const at = new Map(composeMembers.map(m => [m.key, new Map()]));      // 成員 → keyOf(站名, 分) → 停靠的車（只收自己公司的區間）
    items.forEach(it => eachStop(it, false, (n, tt) => {
        const members = wanted.get(n);
        if (!members) return;
        const key = keyOf(n, tt), stops = at.get(it.train._member);
        if (!members.includes(it.train._member)) members.push(it.train._member);
        if (stops.has(key)) stops.get(key).push(it); else stops.set(key, [it]);
    }));
    const dirOf = (path) => [path.slice(path.lastIndexOf('/', path.length - 2) + 1, -1)];   // data/Japan/Tokyu/ → [Tokyu]
    const known = new Map();   // 站名 → 有這個站的成員
    composeMembers.forEach(m => new Set([...m.names.values()].map(numberOf)).forEach(n => {
        if (wanted.has(n)) known.set(n, [...(known.get(n) || []), m.key]);
    }));
    const linked = (x, y) => (x.train.coupled_with || []).some(c => c.action === 'direct' && String(c.train_id) === String(y.train.no));
    const gone = new Set();    // 已併進別組的
    for (const it of through) {
        const hits = new Map(), stops = new Map();     // stops：成員 → 他社區間裡屬於該成員的站數
        const route = [], matched = new Map();         // 他社區間的站名（依序、不重複）；對方的車 → 相符的站
        eachStop(it, true, (n, tt, path) => {
            if (route.includes(n)) return;             // 兩段他社區間的交界站會各記一次
            route.push(n);
            const seen = new Set();
            (known.get(n) || []).forEach(key => stops.set(key, (stops.get(key) || 0) + 1));
            const others = path === true ? wanted.get(n) : dirOf(path);      // 他社區間有註明是哪家的，只比那家
            for (const d of [0, -1, 1]) for (const key of others) for (const o of key !== it.train._member && at.get(key)?.get(keyOf(n, tt + d)) || []) {
                if (seen.has(o)) continue;
                seen.add(o);
                hits.set(o, (hits.get(o) || 0) + (d ? 1 : 1.01));   // 同分數時選時刻完全相同的
                if (matched.has(o)) matched.get(o).push(n); else matched.set(o, [n]);
            }
        });
        const alongside = (o) => {
            const theirs = new Set();
            o.train.segments.forEach(seg => seg.s.forEach(sid => theirs.add(nameOf(sid))));
            return sameWay(route, matched.get(o), theirs);
        };
        const mine = clusterOf.get(it);
        let best = null, score = 1.5;
        hits.forEach((n, o) => {
            // 已有同公司的車在那一組裡，就是另一班；除非那兩筆互相標了直通（JR 常磐緩行線在 綾瀬 把一班車記成兩筆）
            if (n > score && n * 2 >= stops.get(o.train._member) && clusterOf.get(o) !== mine &&
                !clusterOf.get(o).some(x => mine.some(y => x.train._member === y.train._member && !linked(x, y) && !linked(y, x))) && alongside(o)) {
                best = o; score = n;
            }
        });
        if (!best) continue;
        const other = clusterOf.get(best);
        other.forEach(o => { mine.push(o); clusterOf.set(o, mine); });
        gone.add(other);
    }
    const left = clusters.filter(cl => !gone.has(cl));
    clusters.length = 0;
    for (const cl of left) clusters.push(cl);
}

// yest：'all' 前一天整份 | 'crossing' 只留可能跨夜的車（合併前先篩，快很多）| 'none' 不讀
async function fetchComposedDay(dateOrType, yestMode = 'all') {
    const links = settings.station_links || {};
    const stationName = new Map();
    topology.segments.forEach(seg => seg.stations.forEach(st => stationName.set(st.id, st.name)));
    const parts = await Promise.all(composeMembers.map(async m => {
        // 成員若用平假日按鈕（WEEKEND_SELECT），把日期換成 weekday/holiday
        let arg = dateOrType;
        if (m.settings.calendar_type === "WEEKEND_SELECT" && /\d{4}-\d{2}-\d{2}/.test(dateOrType)) {
            const d = new Date(dateOrType);
            arg = (d.getDay() === 0 || d.getDay() === 6 || holidaySet.has(dateOrType)) ? 'holiday' : 'weekday';
        }
        try {
            if (m.settings.data_fetch_strategy === 'SINGLE_FILE') {
                // 全年一份班表的觀光線：公休日不能照樣畫出來
                const res = await fetchFile(`${m.path}json/available_dates.json`, { cache: 'no-cache' });
                if (res.ok && !(await res.json()).includes(dateOrType)) return { m, d: { today: [], yest: null } };
            }
            const d = await fetchSystemDay(m.path, m.settings, arg, m.holidays, yestMode === 'crossing' ? mayCrossMidnight : yestMode !== 'none');
            return { m, d };
        } catch (e) {
            console.warn(`組合成員 ${m.key} 載入失敗`, e);
            return { m, d: { today: [], yest: null }, failed: true };
        }
    }));
    const cidx = buildComposeIndex();
    const adapt = (list, m) => adaptMemberTrains(list, m, links, cidx, stationName);
    const today = mergeComposedTrains(parts.map(p => adapt(p.d.today, p.m)), stationName);
    const ys = parts.filter(p => p.d.yest);
    const yest = ys.length ? mergeComposedTrains(ys.map(p => adapt(p.d.yest, p.m)), stationName) : null;
    return { today, yest, failed: parts.filter(p => p.failed).map(p => p.m.path) };
}


// ==========================================
// 🌟 載入時刻表 (完美融合雙軌策略 + 跨夜殘影合成技術)
// ==========================================
// 原始班表中「可能」跨夜的車：有 23:00 之後或 4:00 之前的時間，或時間倒流（跨夜折回、
// 區段順序顛倒）。寧可多收，真正是否跨夜仍由處理後的 >= 1440 判定。
function mayCrossMidnight(train) {
    let prev = -Infinity;
    for (const seg of (train.segments || [])) {
        for (const t of seg.t) {
            if (typeof t !== 'number') continue;
            if (t >= 1380 || t < 240 || t < prev) return true;
            prev = t;
        }
    }
    return false;
}

// 路段依時刻排序。凌晨（4:00 前）的路段算前一天的深夜，避免被丟到最前面；
// 整班車都沒有傍晚以後的路段時，就是凌晨才開的車（03:33 開、07:25 到），照原本的時刻排
function sortTrainSegments(train) {
    const start = (seg) => (seg.t && seg.t[0] !== null && seg.t[0] !== undefined) ? seg.t[0] : 0;
    const late = (train.segments || []).some(seg => start(seg) >= 1020);
    const at = (seg) => late && start(seg) < 240 ? start(seg) + 1440 : start(seg);
    if (train.segments) train.segments.sort((a, b) => at(a) - at(b));
}

// ==========================================
// 🎨 視覺優化濾鏡與時間校正
// ==========================================
function optimizeTrainTimesForDisplay(trainsData) {
    trainsData.forEach(train => {
        if (!train.segments) return;
        
        train.segments.forEach(seg => {
            // 🌟 1. 跨夜防呆：確保時間絕對不會「倒流」
            let lastT = seg.t[0];
            for (let i = 1; i < seg.t.length; i++) {
                if (seg.t[i] < lastT && (lastT - seg.t[i]) > 300) { 
                    seg.t[i] += 1440; 
                }
                lastT = Math.max(lastT, seg.t[i]); 
            }

            // 通過站 (v=2) 不參與步驟 2/3 的調整，最後依原始時間比例重新對應（步驟 4）。
            // 否則停靠站被撐開 0.5 分後，緊接其後的通過站會落在它發車之前 → 線條折返
            // （如 横須賀線 1314S 新川崎 891 停 → 川崎 891.25 通過）。
            const isPass = (k) => seg.v && seg.v[k] === 2;
            const origT = seg.t.slice();

            // ==========================================
            // 🌟 2. 新增：防止 0 分鐘瞬移 (垂直線掉落)
            // ==========================================
            let prevStopDepIdx = isPass(0) ? -1 : 1;
            for (let i = 2; i < seg.t.length; i += 2) {
                if (isPass(i / 2)) continue;
                if (prevStopDepIdx < 0) { prevStopDepIdx = i + 1; continue; }
                let prevDep = seg.t[prevStopDepIdx]; // 上一個停靠站的發車時間
                let currArr = seg.t[i];     // 這站到達時間
                prevStopDepIdx = i + 1;

                // 如果這站的到達時間 <= 上一站的發車時間 (行車時間為 0)
                if (currArr <= prevDep) {
                    // 強制給予 0.5 分鐘的物理行駛時間，產生合理的斜率
                    seg.t[i] = prevDep + 0.5; 
                    
                    // 如果到達時間被往後推，擠到了這站原本的發車時間，發車時間也要順延
                    if (seg.t[i + 1] < seg.t[i]) {
                        seg.t[i + 1] = seg.t[i];
                    }
                }
            }

            // 🌟 3. 撐開停靠站的水平線
            for (let i = 0; i < seg.t.length; i += 2) {
                if (seg.t[i] === seg.t[i + 1] && seg.v[i / 2] !== 2) {
                    
                    // 🌟 玩家神級發現：併結站特判！
                    // 如果這台車在這個站發生拆解/併結，絕對不加 0.5 offset！
                    // 否則會導致它跟伴侶車的出發時間錯開 0.5 分鐘，造成黃線無法完美重疊。
                    let isCouplingStation = false;
                    if (train.coupled_with) {
                        let stId = seg.s[i / 2];
                        isCouplingStation = train.coupled_with.some(c => (c.action === "split" || c.action === "merge") && String(c.station_id) === String(stId));
                    }
                    
                    if (!isCouplingStation) {
                        seg.t[i + 1] += 0.5;
                    }
                }
            }

            // 🌟 4. 通過站依原始時間比例，重新對應到前後停靠站調整後的區間
            const n = seg.s.length;
            let k = 0;
            while (k < n) {
                if (!isPass(k)) { k++; continue; }
                let startK = k;
                while (k < n && isPass(k)) k++;
                let a = startK - 1, b = k;          // 前後停靠站（可能不存在）
                if (a >= 0 && b < n) {
                    let o0 = origT[a * 2 + 1], o1 = origT[b * 2];
                    let n0 = seg.t[a * 2 + 1], n1 = seg.t[b * 2];
                    // 到、發分開換算：通過但有停留的（運轉停車、會車）要保留停留時間
                    for (let i = startK * 2; i < b * 2; i++) {
                        let r = (o1 > o0) ? (origT[i] - o0) / (o1 - o0) : ((i >> 1) - a) / (b - a);
                        r = Math.min(Math.max(r, 0), 1);
                        seg.t[i] = n0 + (n1 - n0) * r;
                    }
                }
            }
            // 最後保險：時間單調不減（段頭/段尾沒有前後停靠站可對應的通過站）
            for (let i = 1; i < seg.t.length; i++) {
                if (seg.t[i] < seg.t[i - 1]) seg.t[i] = seg.t[i - 1];
            }
        });
    });
}

// ==========================================
// 🌟 資料水合引擎：自動建立雙向併結/直通指標 (修復跨夜車覆蓋 Bug)
// ==========================================
function buildBidirectionalCoupling(timetableData) {
    if (!timetableData) return;

    // 車號索引：[今天, 昨天殘影] 各一張表。逐筆 filter 整份班表在上萬班車的系統
    // （如 JR 東日本）會是 O(n²)，載入時卡上好幾秒。
    const idOf = t => String(t.no || t.train_no || t.id);
    const byId = [new Map(), new Map()];
    timetableData.forEach(t => {
        const index = byId[t._isYesterday ? 1 : 0];
        const id = idOf(t);
        if (!index.has(id)) index.set(id, []);
        index.get(id).push(t);
    });

    timetableData.forEach(train => {
        if (!train.coupled_with) return;

        let myId = idOf(train);
        let currentCouples = [...train.coupled_with];

        currentCouples.forEach(c => {
            if (c.action === "direct_from" || c._is_backward) return;

            let partnerId = String(c.train_id);

            // 今天的車只配對今天的車，昨天的殘影只配對昨天的殘影
            let partners = byId[train._isYesterday ? 1 : 0].get(partnerId) || [];

            let reverseAction = c.action === "direct" ? "direct_from" : c.action;

            partners.forEach(partner => {
                if (!partner.coupled_with) partner.coupled_with = [];

                let exists = partner.coupled_with.some(pc =>
                    String(pc.train_id) === myId && pc.action === reverseAction
                );

                if (!exists) {
                    partner.coupled_with.push({
                        train_id: myId,
                        action: reverseAction,
                        station_id: c.station_id,
                        _is_backward: true
                    });
                }
            });
        });
    });
}

// ==========================================
// 🔁 轉乘搜尋：演算法
//   反向 profile Connection Scan：從迄站往回掃一遍全天的「相鄰停靠站區間」，
//   一次得到起站所有出發時刻的最佳方案（每種轉乘次數各自的最早抵達）。
//   - 直通／拆解／併結（coupled_with）視為不必下車，不計轉乘
//   - map_transfers 相連的站視為同一個車站群，換站另加步行時間；標 "walk" 的（東京↔大手町）不算同一站，
//     但可以步行過去轉乘，起訖端也可以，那段步行會算進行程時間（walkFrom、walkTo）
//   - 他社區間（is_other）略過，不能在那裡上下車（該社時刻表不完整）
//   - 經由站（searchChain）：由最後一段往回算，前一段抵達經由站時接到下一段的結果。各段可以是不同公司、
//     不同日期的索引；不停留的經由站可以坐同一班車經過（以原始主鍵認車）
//   狀態都放在數值陣列裡（全國查詢有上百萬個區間，用物件會吃掉 1 GB 以上的記憶體）
//   單一系統由 main.js 直接呼叫；全國由 transfer_worker.js 在背景執行
// ==========================================
const TransferSearch = (() => {
    const MAX_TRANSFERS = 20;     // 「不限」時的計算上限；JR 東日本全站配對實測最多需 13 次
    const MAX_CHAIN = 30;         // 有經由站時全程的上限（eFresh 是 32 位元的旗標）
    const WALK_EXTRA = 5;          // 換到相連的另一個車站（map_transfers）額外的步行分鐘；settings.transfer_walk 可另外指定，單獨一對則寫在第三項
    const TRANSFER_WORTH = 5;      // 多轉乘一次至少要省下的分鐘數，否則不列出
    const ARR = 100000;            // 成本 = 抵達時刻 × ARR + 乘車分鐘（同時抵達時選少繞路的）
    const INF = 0x7FFFFFFF;        // 抵達時刻在 14 天內都不會溢位
    const END = 0, THROUGH = 1, TRANSFER = 2, VIA = 3, VIA_THROUGH = 4;

    const noOf = (train) => String(train.no || train.train_no || train.id || '');
    // 班次屬於哪個營運日（0＝查詢當天）；同號車每天都有一班，直通只能配同一天的
    const dayOf = (train) => train._isYesterday ? -1 : train._day || 0;
    const keysOf = (train) => (train._nos || [noOf(train)]).map(no => `${no}|${dayOf(train)}`);

    // 列車 → 停靠站序列（通過站略去；段與段的交會站合併成一站）
    // in/out：到站與發車各在 train.segments 的 [第幾段, 第幾站]
    function stopsOf(train, known) {
        const stops = [];
        (train.segments || []).forEach((seg, k) => {
            if (seg.is_other || !seg.s.length) return;
            const last = stops[stops.length - 1];
            // 跨午夜的車換到下一段時，時刻可能又從 0 起算 → 接續前一段
            const shift = last && seg.t[0] < last.arr - 300 ? 1440 : 0;
            for (let i = 0; i < seg.s.length; i++) {
                const sid = String(seg.s[i]);
                const pass = !!seg.v && seg.v[i] === 2;
                const joint = i === 0 && last && last.sid === sid;
                // 段中間的通過站最後都會略去，不必建物件
                if (pass && !joint && i > 0 && i < seg.s.length - 1) continue;
                const arr = seg.t[i * 2] + shift, dep = seg.t[i * 2 + 1] + shift;
                if (joint) {
                    last.dep = Math.max(last.dep, dep);
                    last.pass = last.pass && pass;
                    last.out = [k, i];
                    continue;
                }
                stops.push({ sid, arr, dep, pass, ok: known.has(sid), in: [k, i], out: [k, i] });
            }
        });
        const out = stops.filter(s => !s.pass && !isNaN(s.arr) && !isNaN(s.dep));
        // 時刻不能倒退，否則掃描順序會亂掉
        for (let i = 1; i < out.length; i++) {
            const a = out[i - 1], b = out[i];
            if (b.arr >= a.dep) continue;
            if (a.ok && b.ok && known.get(a.sid).group === known.get(b.sid).group) {
                // 兩家公司的交界站：各記各的到發時刻，差個幾分 → 兩邊都取最早到、最晚開
                a.arr = b.arr = Math.min(a.arr, b.arr);
                a.dep = b.dep = Math.max(a.dep, b.dep);
            } else {
                b.arr = a.dep;
                b.dep = Math.max(b.dep, b.arr);
            }
        }
        return out;
    }

    // { topology, map_transfers, timetable, transfer_walk } → 可重複查詢的索引
    function createIndex({ topology, map_transfers, timetable, transfer_walk = WALK_EXTRA }) {
        // 車站群：map_transfers 相連的站可互相轉乘；標 "walk" 的不併進同一群，另記在 near
        const stations = new Map();
        topology.segments.forEach(seg => seg.stations.forEach(st => {
            const id = String(st.id);
            if (!stations.has(id)) stations.set(id, { id, n: stations.size, name: st.name, lines: [], group: null, near: [] });
            const s = stations.get(id);
            if (seg.name && !s.lines.includes(seg.name)) s.lines.push(seg.name);
        }));
        const parent = new Map([...stations.keys()].map(id => [id, id]));
        const find = (x) => { while (parent.get(x) !== x) x = parent.get(x); return x; };
        const walks = [], minutes = new Map();          // minutes：第三項寫數字的轉乘對，步行分鐘不用 transfer_walk
        (map_transfers || []).forEach(([a, b, kind]) => {
            if (typeof kind === 'number') { minutes.set(`${a}\n${b}`, kind); minutes.set(`${b}\n${a}`, kind); }
            if (kind === 'walk') { walks.push([String(a), String(b)]); return; }
            if (parent.has(String(a)) && parent.has(String(b))) parent.set(find(String(a)), find(String(b)));
        });
        const groups = new Map();
        stations.forEach((s, id) => {
            const root = find(id);
            if (!groups.has(root)) groups.set(root, []);
            groups.get(root).push(id);
            s.group = groups.get(root);
        });
        walks.forEach(([a, b]) => {
            const x = stations.get(a), y = stations.get(b);
            if (!x || !y || x.group === y.group) return;
            [[x, y], [y, x]].forEach(([p, q]) => p.group.forEach(id => {
                const s = stations.get(id);
                s.near = [...new Set([...s.near, ...q.group])];
            }));
        });
        const list = [...stations.values()];
        const groupOf = list.map(s => Int32Array.from([...s.group, ...s.near], id => stations.get(id).n));     // 走得到的站
        const walkOf = groupOf.map((ns, i) => Int32Array.from(ns, n => n === i ? 0 : minutes.get(`${list[i].id}\n${list[n].id}`) ?? transfer_walk));   // 走到那裡的分鐘

        // 停靠站攤平：第 t 班車的停靠站是 start[t] .. start[t + 1] - 1；
        // 區間（hop）以前一個停靠站的編號代表，每班車最後一個停靠站沒有區間
        const trips = [], byNo = new Map(), start = [0];
        const sSt = [], sOk = [], sArr = [], sDep = [], sPos = [];
        timetable.forEach(train => {
            if (train.tour_only) return;        // 郵輪式列車：只賣整團行程，一般人不能搭
            const stops = stopsOf(train, stations);
            if (stops.length < 2) return;
            const trip = { n: trips.length, train, through: null, entry: null };
            trips.push(trip);
            const no = noOf(train);
            if (byNo.has(no)) byNo.get(no).push(trip); else byNo.set(no, [trip]);
            for (const s of stops) {
                sSt.push(s.ok ? stations.get(s.sid).n : -1);
                sArr.push(s.arr); sDep.push(s.dep);
                sPos.push(s.in[0], s.in[1], s.out[0], s.out[1]);
            }
            start.push(sSt.length);
        });
        const N = sSt.length;
        const S = {
            st: Int32Array.from(sSt), arr: Float32Array.from(sArr), dep: Float32Array.from(sDep),
            pos: Uint16Array.from(sPos), trip: new Int32Array(N), start: Int32Array.from(start),
        };
        for (let t = 0; t < trips.length; t++) S.trip.fill(t, start[t], start[t + 1]);

        // 同一列車換車次：前車的某個 hop 之後可直接坐到後車的某個 hop
        const sidAt = (trip, i) => S.st[start[trip.n] + i];
        const count = (trip) => start[trip.n + 1] - start[trip.n];
        // 同一個站：id 相同，或兩家公司各自的同名轉乘站（直通車在邊界站換公司，前後車各記自己的站 id）
        const samePlace = (x, y) => x >= 0 && y >= 0 &&
            (x === y || (list[x].group === list[y].group && list[x].name === list[y].name));
        // 先找 id 相同的；併結的兩家公司各記自己的站 id 時（富士回遊 在 大月），再找同名的轉乘站
        const at = (trip, id) => {
            const n = stations.has(id) ? stations.get(id).n : -2;
            for (let i = 0; i < count(trip); i++) if (sidAt(trip, i) === n) return i;
            for (let i = 0; i < count(trip); i++) if (samePlace(sidAt(trip, i), n)) return i;
            return -1;
        };
        const link = (a, i, b, j) => {
            const gap = S.dep[start[b.n] + j] - S.arr[start[a.n] + i];
            if (i < 1 || j >= count(b) - 1 || gap < 0 || gap > 60) return;
            a.through = a.through || new Map();
            const from = start[a.n] + i - 1, to = start[b.n] + j;
            const next = a.through.get(from) || [];
            if (!next.includes(to)) next.push(to);
            a.through.set(from, next);
            (b.entry = b.entry || new Set()).add(to);
        };
        trips.forEach(a => (a.train.coupled_with || []).forEach(c => {
            for (const b of byNo.get(String(c.train_id)) || []) {
                if (b === a || dayOf(a.train) !== dayOf(b.train)) continue;
                const end = count(a) - 1;
                if (samePlace(sidAt(a, end), sidAt(b, 0))) { link(a, end, b, 0); continue; }
                if (c.action !== 'split' && c.action !== 'merge') continue;
                const id = String(c.station_id);
                const i = at(a, id), j = at(b, id);
                if (i < 0 || j < 0) continue;
                if (i === end || j === 0) link(a, i, b, j);   // 併入別車，或由本車拆出
            }
        }));

        // 掃描順序：發車由晚到早；同一班車後面的區間先掃
        const order = new Int32Array(N - trips.length);
        let m = 0;
        for (let t = 0; t < trips.length; t++) for (let h = start[t]; h < start[t + 1] - 1; h++) order[m++] = h;
        order.sort((x, y) => S.dep[y] - S.dep[x] ||
            (S.trip[x] === S.trip[y] ? y - x : S.arr[y + 1] - S.arr[x + 1]));
        return { stations, list, groupOf, walkOf, trips, S, order, walk: transfer_walk, last: null };
    }

    // 只增不減的數值陣列
    function pool(Type, size) {
        const p = { a: new Type(size), n: 0 };
        p.reserve = (k) => {
            if (p.n + k <= p.a.length) return;
            const bigger = new Type(Math.max(p.a.length * 2, p.n + k));
            bigger.set(p.a);
            p.a = bigger;
        };
        p.push = (x) => { if (p.n === p.a.length) p.reserve(1); p.a[p.n] = x; return p.n++; };
        return p;
    }

    // 迄站的全天 profile：每站一串出發時刻（由晚到早），各記下每種轉乘次數的成本與接下來怎麼走
    //   leg  = 在哪個區間上車（legHop）、怎麼下車（legExit）
    //   exit = 在哪個區間結束後下車（exHop）、之後是抵達／直通／轉乘（exVia）、接哪個 leg（exNext）
    // onward（選用）：迄站是經由站，之後接 { idx, p, stay }＝下一段的索引、profile 與停留分鐘；成本是全程終點的抵達時刻
    // boardAt（選用）：起站是經由站，記下每班車從這裡開出時的狀態，供前一段坐同一班車過來的人接續
    function buildProfile(idx, toId, minTransfer, excluded, maxTransfers, onward = null, boardAt = null) {
        const key = onward || boardAt ? null : [toId, minTransfer, maxTransfers, [...excluded].sort().join()].join('|');
        if (key && idx.last && idx.last.key === key) return idx.last;

        const { S, order, trips, groupOf, list: places } = idx;
        const K = maxTransfers + 1;
        const target = new Uint8Array(groupOf.length);
        const goal = idx.stations.get(toId);
        goal.near.forEach(id => { target[idx.stations.get(id).n] = 2; });       // 在這裡下車，再走到迄站
        goal.group.forEach(id => { target[idx.stations.get(id).n] = 1; });
        const skip = Uint8Array.from(trips, t => (excluded.has(t.train.type) || (t.train._tags || []).some(x => excluded.has(x)) ? 1 : 0));

        const legHop = pool(Int32Array, 4096), legExit = pool(Int32Array, 4096);
        const exHop = pool(Int32Array, 4096), exVia = pool(Uint8Array, 4096), exNext = pool(Int32Array, 4096);
        const eDep = pool(Int32Array, 4096), eCost = pool(Int32Array, 4096 * K), eLeg = pool(Int32Array, 4096 * K), eFresh = pool(Int32Array, 4096);
        const at = groupOf.map(() => null);                // 站 → 該站 entry 編號，出發由晚到早

        // 各班車目前的狀態：從現在這個區間坐下去的成本與下車方式
        const slot = new Int32Array(trips.length).fill(-1);
        const rDep = pool(Int32Array, 1024), rCost = pool(Int32Array, 1024 * K), rExit = pool(Int32Array, 1024 * K);
        const snaps = new Map();                           // 別車會直通進來的區間，留下當時的狀態

        const cost = new Int32Array(K), exit = new Int32Array(K), via = new Int8Array(K), next = new Int32Array(K);

        // 經由站的出發站（下一段的索引）：同一站群，或步行可到的站
        const leaving = [], stay = onward ? onward.stay : 0, wait = Math.max(minTransfer, stay);
        if (onward) {
            const v = onward.idx.stations.get(toId);
            v.group.forEach(id => leaving.push({ id, n: onward.idx.stations.get(id).n, near: false }));
            v.near.forEach(id => leaving.push({ id, n: onward.idx.stations.get(id).n, near: true }));
        }
        const board = new Map();                           // 班次 → 從起站開出時的狀態（boardAt）
        const boarding = new Uint8Array(groupOf.length);
        if (boardAt) idx.stations.get(boardAt).group.forEach(id => { boarding[idx.stations.get(id).n] = 1; });

        const lookup = (st, t) => {
            const list = at[st];
            if (!list || eDep.a[list[0]] < t) return -1;
            let lo = 0, hi = list.length - 1;              // 最後一個 dep >= t
            while (lo < hi) {
                const mid = (lo + hi + 1) >> 1;
                if (eDep.a[list[mid]] >= t) lo = mid; else hi = mid - 1;
            }
            return list[lo];
        };

        for (let o = 0; o < order.length; o++) {
            const hop = order[o], n = S.trip[hop];
            if (skip[n]) continue;
            const trip = trips[n];
            const from = S.st[hop], to = S.st[hop + 1];
            const dep = Math.floor(S.dep[hop]), arr = Math.floor(S.arr[hop + 1]);
            const ride = Math.max(arr - dep, 0);
            let r = slot[n];
            via.fill(-1);
            let changed = false;

            if (r >= 0) {
                const base = r * K, more = Math.max(rDep.a[r] - dep, 0);
                for (let k = 0; k < K; k++) {
                    const c = rCost.a[base + k];
                    cost[k] = c === INF ? INF : c + more;
                    exit[k] = rExit.a[base + k];
                }
            } else cost.fill(INF);

            const through = trip.through && trip.through.get(hop);
            if (to >= 0 && target[to] && onward) {
                const { p } = onward, shift = stay ? 0 : 1;      // 特地停留的站不算轉乘
                for (const d of leaving) {
                    if (d.near && target[to] === 2) continue;    // 兩頭都用走的等於沒去
                    const walk = d.near || target[to] === 2 || d.id !== places[to].id ? idx.walkOf[to][groupOf[to].indexOf(d.n)] ?? idx.walk : 0;
                    const e = p.lookup(d.n, arr + wait + walk);
                    if (e < 0) continue;
                    const base = e * K - shift;
                    for (let k = shift; k < K; k++) {
                        const c0 = p.eCost.a[base + k];
                        if (c0 !== INF && c0 + ride < cost[k]) {
                            cost[k] = c0 + ride; via[k] = VIA; next[k] = p.eLeg.a[base + k]; changed = true;
                        }
                    }
                }
                // 不停留：坐同一班車（或直通的下一班）繼續走
                if (!stay && target[to] === 1) {
                    const rest = hop + 2 < S.start[n + 1] ? [hop + 1] : [];
                    for (const h of rest.concat(through || [])) for (const key of keysOf(trips[S.trip[h]].train)) {
                        const snap = p.board.get(key)?.find(x => Math.abs(x.dep - S.dep[h]) <= 1.5);
                        if (!snap) continue;
                        const more = Math.max(snap.dep - dep, 0);
                        for (let k = 0; k < K; k++) {
                            if (snap.cost[k] === INF || snap.cost[k] + more >= cost[k]) continue;
                            cost[k] = snap.cost[k] + more; via[k] = VIA_THROUGH; changed = true;
                            next[k] = p.legHop.push(snap.hop); p.legExit.push(snap.exit[k]);
                        }
                        break;
                    }
                }
            } else if (to >= 0 && target[to]) {
                const c = (arr + (target[to] === 2 ? idx.walk : 0)) * ARR + ride;
                for (let k = 0; k < K; k++) if (c < cost[k]) { cost[k] = c; via[k] = END; next[k] = -1; changed = true; }
            }
            if (through) for (const nextHop of through) {
                const snap = snaps.get(nextHop);
                if (!snap) continue;
                const more = Math.max(snap.dep - dep, 0);
                for (let k = 0; k < K; k++) {
                    if (snap.cost[k] === INF) continue;
                    const c = snap.cost[k] + more;
                    if (c < cost[k]) {
                        cost[k] = c; via[k] = THROUGH; changed = true;
                        next[k] = legHop.push(nextHop); legExit.push(snap.exit[k]);
                    }
                }
            }
            if (to >= 0) {
                const group = groupOf[to];
                for (let g = 0; g < group.length; g++) {
                    const e = lookup(group[g], arr + minTransfer + idx.walkOf[to][g]);
                    if (e < 0) continue;
                    const base = e * K - 1;
                    for (let k = 1; k < K; k++) {
                        const c0 = eCost.a[base + k];
                        if (c0 !== INF && c0 + ride < cost[k]) {
                            cost[k] = c0 + ride; via[k] = TRANSFER; next[k] = eLeg.a[base + k]; changed = true;
                        }
                    }
                }
            }
            if (cost[K - 1] === INF) continue;

            if (changed) for (let k = 0; k < K; k++) if (via[k] >= 0) {
                exit[k] = exHop.push(hop); exVia.push(via[k]); exNext.push(next[k]);
            }
            if (r < 0) {
                r = slot[n] = rDep.push(dep);
                rCost.reserve(K); rCost.n += K;
                rExit.reserve(K); rExit.n += K;
            }
            rDep.a[r] = dep;
            rCost.a.set(cost, r * K);
            rExit.a.set(exit, r * K);
            if (trip.entry && trip.entry.has(hop)) snaps.set(hop, { dep, cost: cost.slice(), exit: exit.slice() });

            if (from < 0) continue;
            if (boarding[from]) {
                const snap = { hop, dep: S.dep[hop], cost: cost.slice(), exit: exit.slice() };
                keysOf(trip.train).forEach(key => { if (board.has(key)) board.get(key).push(snap); else board.set(key, [snap]); });
            }
            const list = at[from];
            const front = list ? list[list.length - 1] * K : -1;
            let fresh = 0;
            for (let k = 0; k < K; k++) if (cost[k] < (front < 0 ? INF : eCost.a[front + k])) fresh |= 1 << k;
            if (!fresh) continue;
            const e = eDep.push(dep);
            eFresh.push(fresh);
            eCost.reserve(K); eLeg.reserve(K);
            for (let k = 0; k < K; k++) {
                if (fresh >> k & 1) {
                    eCost.a[eCost.n++] = cost[k];
                    // 相同下車方式的 k 共用同一個 leg
                    const same = k > 0 && (fresh >> (k - 1) & 1) && exit[k] === exit[k - 1];
                    eLeg.a[eLeg.n] = same ? eLeg.a[eLeg.n - 1] : legHop.push(hop);
                    if (!same) legExit.push(exit[k]);
                    eLeg.n++;
                } else {
                    eCost.a[eCost.n++] = front < 0 ? INF : eCost.a[front + k];
                    eLeg.a[eLeg.n++] = front < 0 ? -1 : eLeg.a[front + k];
                }
            }
            if (list) list.push(e); else at[from] = [e];
        }
        const profile = { key, K, at, eDep, eCost, eLeg, eFresh, legHop, legExit, exHop, exVia, exNext, lookup, board, onward, toId };
        if (key) idx.last = profile;
        return profile;
    }

    // leg 鏈 → 方案 { dep, arr, transfers, legs: [{ train, stops, from, to, dep, arr, through, via }] }
    //   via（選用）：上車前先到了經由站 { sid, stay }
    function toJourney(idx, p, leg) {
        const legs = [];
        let through = false, transfers = 0, via = null;
        for (let cur = leg; cur >= 0;) {
            const { S, trips, list } = idx;
            const hop = p.legHop.a[cur], ex = p.legExit.a[cur], off = p.exHop.a[ex];
            const stops = [];
            for (let i = hop; i <= off + 1; i++) stops.push({
                sid: S.st[i] < 0 ? null : list[S.st[i]].id, arr: S.arr[i], dep: S.dep[i],
                in: [S.pos[i * 4], S.pos[i * 4 + 1]], out: [S.pos[i * 4 + 2], S.pos[i * 4 + 3]],
            });
            legs.push({
                train: trips[S.trip[hop]].train, stops, through, via,
                from: stops[0].sid, to: stops[stops.length - 1].sid,
                dep: Math.floor(S.dep[hop]), arr: Math.floor(S.arr[off + 1]),
            });
            const how = p.exVia.a[ex];
            through = how === THROUGH || how === VIA_THROUGH;
            cur = p.exNext.a[ex];
            via = null;
            if (how === VIA || how === VIA_THROUGH) {      // 接下來的 leg 屬於下一段的 profile
                via = { sid: p.toId, stay: p.onward.stay };
                ({ idx, p } = p.onward);
            }
            if (how === TRANSFER || (how === VIA && !via.stay)) transfers++;
        }
        return { dep: legs[0].dep, arr: legs[legs.length - 1].arr, transfers, legs };
    }

    // a 是否讓 b 沒有列出的必要：a 不比 b 差；b 若轉乘較多，省下的時間要夠才值得
    const beats = (a, b) => {
        if (a.transfers > b.transfers) return false;
        const lost = Math.max(a.arr - b.arr, 0) + Math.max(b.dep - a.dep, 0);
        return lost <= (b.transfers - a.transfers) * TRANSFER_WORTH;
    };

    // 全天的方案，依出發時刻排序
    const searchIndex = (idx, from, to, options) => searchChain([{ idx, from, to }], options);

    // 依序走完 chain 各段的方案。chain：[{ idx, from, to, stay }]，stay＝到了 to 之後至少停留幾分鐘（0＝只經過）
    function searchChain(chain, { minTransfer = 3, excluded = new Set(), maxTransfers = MAX_TRANSFERS, minDep = 0 } = {}) {
        let p = null;
        for (let i = chain.length - 1; i >= 0; i--) {
            const c = chain[i], a = c.idx.stations.get(c.from), b = c.idx.stations.get(c.to);
            if (!a || !b || a.group === b.group) return [];
            p = buildProfile(c.idx, c.to, minTransfer, excluded, maxTransfers,
                p && { idx: chain[i + 1].idx, p, stay: c.stay || 0 }, i ? c.from : null);
        }
        const { idx, from: fromId } = chain[0], last = chain[chain.length - 1], toId = last.to;
        const from = idx.stations.get(fromId), first = idx.stations.get(chain[0].to), to = last.idx.stations.get(toId);
        let found = [];
        const collect = (sid, walk) => {
            for (const e of p.at[idx.stations.get(sid).n] || []) {
                if (p.eDep.a[e] - walk < minDep) continue;          // 前一天就出發的跨夜車
                for (let k = 0; k < p.K; k++) {
                    if (!(p.eFresh.a[e] >> k & 1)) continue;
                    const j = toJourney(idx, p, p.eLeg.a[e * p.K + k]);
                    const end = last.idx.stations.get(j.legs[j.legs.length - 1].to);
                    if (chain.length === 1 && end.group === from.group) continue;     // 迄站就在隔壁：繞回起站再走過去沒有意義
                    if (walk) { j.dep -= walk; j.walkFrom = { sid: fromId, min: walk }; }
                    if (end.group !== to.group) { j.arr += idx.walk; j.walkTo = { sid: toId, min: idx.walk }; }
                    found.push(j);
                }
            }
        };
        from.group.forEach(sid => collect(sid, 0));
        from.near.forEach(sid => { if (!first.group.includes(sid)) collect(sid, idx.walk); });
        found.sort((a, b) => a.dep - b.dep || a.arr - b.arr || a.transfers - b.transfers);
        // 相同時刻與轉乘次數只留一個
        const seen = new Set();
        found = found.filter(j => {
            const key = `${j.dep}|${j.arr}|${j.transfers}`;
            return !seen.has(key) && seen.add(key);
        });
        return found.filter(b => !found.some(a => a !== b && beats(a, b)));
    }

    // ---------- 目前開著的系統（依 timetable 物件快取） ----------
    let index = null, source = null;
    // 等時圈：從 fromId 在 t0 出發，limit 分鐘內到得了的每一站與最早抵達時刻（正向 Connection Scan）。
    // 傳回 { stations: [{ id, arr, … }], hops }：搭車到的站另有 train、pos（[上車路段, 下車路段]）、board（上車站）、dep，
    // 以及 src（上車前是從哪一站下車的，null＝起站）；走過去的站只有 walk（從哪一站走來）。
    // hops：搭得到的車跑過的每個停車區間 [from, to, 路段 id（跨路段時 null）, dep, arr]，同一區間只留最早抵達的
    function reachFrom(idx, fromId, t0, limit, { minTransfer = 3, excluded = new Set() } = {}) {
        const { S, order, trips, groupOf, list: places, stations } = idx;
        const count = places.length, end = t0 + limit;
        const best = new Int32Array(count).fill(INF), ready = new Int32Array(count).fill(INF);   // 抵達、可以上車的時刻
        const src = new Int32Array(count).fill(-1), walk = new Int32Array(count).fill(-1);
        const hopIn = new Int32Array(count).fill(-1), hopOut = new Int32Array(count).fill(-1);
        const start = stations.get(fromId);
        if (!start) return { stations: [], hops: [] };
        const ridden = new Map();                              // 路段 id → Map(起訖站編號 → 區間)
        start.near.forEach(id => {
            const n = stations.get(id).n;
            best[n] = ready[n] = t0 + idx.walk; walk[n] = start.n;
        });
        start.group.forEach(id => { const n = stations.get(id).n; best[n] = ready[n] = t0; walk[n] = -1; });

        const on = new Int32Array(trips.length).fill(-1);      // 班次 → 在哪個區間上車
        const enter = new Map();                               // 直通進來的區間 → 原本在哪個區間上車
        for (let o = order.length - 1; o >= 0; o--) {          // order 是發車由晚到早
            const hop = order[o], n = S.trip[hop], dep = Math.floor(S.dep[hop]);
            if (dep < t0) continue;
            if (dep > end) break;
            const train = trips[n].train;
            if (excluded.has(train.type) || (train._tags || []).some(x => excluded.has(x))) continue;
            if (on[n] < 0) {
                const from = S.st[hop];
                if (enter.has(hop)) on[n] = enter.get(hop);
                else if (from >= 0 && ready[from] <= dep) on[n] = hop;
                else continue;
            }
            const through = trips[n].through && trips[n].through.get(hop);
            if (through) for (const next of through) if (!enter.has(next)) enter.set(next, on[n]);
            const to = S.st[hop + 1], arr = Math.floor(S.arr[hop + 1]);
            const from = S.st[hop];
            if (from >= 0 && to >= 0 && from !== to) {
                const k = S.pos[hop * 4 + 2], seg = k === S.pos[(hop + 1) * 4] ? train.segments[k].id : null;
                if (!ridden.has(seg)) ridden.set(seg, new Map());
                const pairs = ridden.get(seg), key = from * count + to, old = pairs.get(key);
                if (old === undefined || S.arr[hop + 1] < S.arr[old + 1]) pairs.set(key, hop);
            }
            if (to < 0 || arr > end || arr >= best[to]) continue;
            best[to] = arr; hopIn[to] = hop; hopOut[to] = on[n]; walk[to] = -1;
            for (let i = 0; i < groupOf[to].length; i++) {
                const g = groupOf[to][i], extra = idx.walkOf[to][i];
                if (arr + extra < best[g] && arr + extra <= end) { best[g] = arr + extra; walk[g] = to; }
                if (arr + extra + minTransfer < ready[g]) { ready[g] = arr + extra + minTransfer; src[g] = to; }
            }
        }

        const out = [];
        for (let i = 0; i < count; i++) {
            if (best[i] === INF) continue;
            const r = { id: places[i].id, arr: best[i] };
            if (walk[i] >= 0) r.walk = places[walk[i]].id;
            else if (hopIn[i] >= 0) {
                const a = hopOut[i], b = hopIn[i], board = S.st[a];
                r.train = trips[S.trip[a]].train;
                // 直通換了車次時，下車路段在另一班車上 → 只取上車那班的
                r.pos = [S.pos[a * 4 + 2], S.trip[a] === S.trip[b] ? S.pos[(b + 1) * 4] : null];
                r.board = places[board].id;
                r.dep = Math.floor(S.dep[a]);
                r.src = src[board] < 0 ? null : places[src[board]].id;
            }
            out.push(r);
        }
        const hops = [];
        ridden.forEach((pairs, seg) => pairs.forEach(hop =>
            hops.push([places[S.st[hop]].id, places[S.st[hop + 1]].id, seg, S.dep[hop], S.arr[hop + 1]])));
        return { stations: out, hops };
    }

    function getIndex() {
        if (!index || source.timetable !== timetable || source.topology !== topology) {
            source = { timetable, topology };
            index = createIndex({ topology, timetable, map_transfers: settings.map_transfers, transfer_walk: settings.transfer_walk });
        }
        return index;
    }
    // stops：依序的車站；stays：各經由站停留的分鐘數
    const search = (stops, stays, options) => searchChain(stops.slice(1).map((to, i) =>
        ({ idx: getIndex(), from: stops[i], to, stay: stays[i] })), options);

    return { search, searchIndex, searchChain, reachFrom, createIndex, getIndex, MAX_TRANSFERS, MAX_CHAIN, WALK_EXTRA, noOf };
})();
