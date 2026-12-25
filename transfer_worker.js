// ==========================================
// 🔁 全國轉乘查詢（背景執行）
//   主程式送來 { id, date, from, to, mode, time, paths, config, options }，回傳 { id, journeys, ... }。
//   只載入 paths 指定的公司，以組合系統（core.js 的 setupComposite，prefix_ids 模式）拼成一份班表；
//   站 id 是「系統目錄名/原 id」，與全國路網圖相同。
//   當天到不了時逐日往後（查抵達時往前）接上別天的班表，時刻一律以查詢當天 0:00 起算的分鐘表示。
// ==========================================
importScripts('core.js' + location.search);

let topology = null, settings = null, timetable = [], holidaySet = new Set();

const MAX_EXTRA_DAYS = 3;      // 最多往後（往前）接幾天
const ENOUGH = 3;              // 符合時間條件的方案少於這個數，就多接一天看看
const USUAL_TRANSFERS = 8;     // 「不限」時先算到 8 次，真的沒有才算到上限

let loaded = { paths: new Set(), date: null, days: new Map(), range: null, index: null };
let latest = 0;                // 最新的查詢編號：做到一半又有新的查詢就放棄舊的

const addDays = (date, n) => {
    const d = new Date(date + 'T00:00:00Z');
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
};

async function loadSystems(paths, config) {
    if (paths.every(p => loaded.paths.has(p))) return;
    const all = new Set([...loaded.paths, ...paths]);
    loaded = { paths: all, date: null, days: new Map(), range: null, index: null };
    settings = {
        prefix_ids: true, calendar_type: 'WEEKDAY_BITMAP', data_fetch_strategy: 'WEEKEND_FILE',
        compose: [...all].map(path => ({ path })), station_links: {}, map_transfers: config.transfers,
    };
    if (config.holiday_calendar) {
        const res = await fetch(config.holiday_calendar, { cache: 'no-cache' });
        if (res.ok) holidaySet = new Set(await res.json());
    }
    topology = await setupComposite(settings);
}

// 班次屬於哪些可排除的類別（network.json 的 transfer_filters）
function tagTrains(trains, filters) {
    const cache = new Map();
    for (const train of trains) {
        const key = `${train._member}|${train.type}`;
        if (!cache.has(key)) cache.set(key, (filters || []).filter(f => f.rules.some(r =>
            r.systems.includes(train._member) && (!r.types || new RegExp(r.types).test(train.type || '')))).map(f => f.name));
        if (cache.get(key).length) train._tags = cache.get(key);
    }
}

// 同一段鐵軌兩家公司的拓樸都有（門司–小倉 在 JR 西日本與 JR 九州），直通車會各有一份 → 只留站較多的那份
function dropDoubledSegments(train, nameOf) {
    const own = train.segments.filter(seg => !seg.is_other);
    if (own.length < 2 || own.every(seg => seg.id.split('/')[0] === own[0].id.split('/')[0])) return;
    const names = new Map(own.map(seg => [seg, new Set(seg.s.map(nameOf))]));
    train.segments = train.segments.filter(seg => seg.is_other || !own.some(o => o !== seg &&
        o.id.split('/')[0] !== seg.id.split('/')[0] && names.get(o).size > names.get(seg).size &&
        [...names.get(seg)].every(n => names.get(o).has(n))));
}

function prepare(trains, day, filters) {
    const names = new Map(topology.segments.flatMap(seg => seg.stations.map(st => [st.id, st.name])));
    trains.forEach(train => {
        dropDoubledSegments(train, (id) => names.get(id) || id);
        sortTrainSegments(train);
    });
    optimizeTrainTimesForDisplay(trains);
    buildBidirectionalCoupling(trains);
    tagTrains(trains, filters);
    if (day) for (const train of trains) {
        train._day = day;
        train.segments.forEach(seg => { seg.t = seg.t.map(t => t + day * 1440); });
    }
    return trains;
}

// 讓 lo..hi 每一天的班表就緒，並附上 lo 前一天跨夜開進來的車
async function loadDays(date, lo, hi, config) {
    if (loaded.date !== date) Object.assign(loaded, { date, days: new Map(), range: null, index: null });
    if (loaded.range === `${lo}|${hi}`) return loaded.index;
    for (let d = lo; d <= hi; d++) {
        if (loaded.days.has(d) && (d > lo || loaded.days.get(d).before)) continue;
        const day = await fetchComposedDay(addDays(date, d), d === lo ? 'crossing' : 'none');
        const before = d === lo && prepare(day.yest || [], d - 1, config.filters)
            .filter(train => train.segments.some(seg => seg.t.some(t => t >= d * 1440)));
        loaded.days.set(d, { trains: prepare(day.today, d, config.filters), before });
    }
    timetable = loaded.days.get(lo).before;
    for (let d = lo; d <= hi; d++) timetable = timetable.concat(loaded.days.get(d).trains);
    loaded.range = `${lo}|${hi}`;
    return (loaded.index = TransferSearch.createIndex({ topology, timetable, map_transfers: settings.map_transfers }));
}

// 顯示需要的資訊在這裡備齊：主程式沒有這些公司的設定檔
// segs：實際坐到的路段。各公司車種名稱不同的車（_type）依坐到的區間標示，顏色用上車那家的
function describe(train, segs) {
    const typed = segs && segs.filter(s => s._type);
    if (typed && typed.length) {
        const { _info, ...rest } = train;
        const kinds = typed.map(s => s._type).filter((k, i, all) => k !== all[i - 1]);
        const info = describe({ ...rest, type: typed[0]._type, _label: kinds.join('→'), _member: typed[0].id.split('/')[0] });
        return { ...info, type: train.type };
    }
    if (train._info) return train._info;
    const m = composeMembers.find(x => x.key === train._member);
    const tc = m.settings.train_color || {};
    const color = (Object.values(tc).some(Array.isArray) ? tc : Object.assign({}, ...Object.values(tc)))[train.type] || null;
    const parts = [];
    if (m.settings.show_train_type !== false && train.type) parts.push(train._label || train.type);
    if (m.settings.show_train_id !== false) parts.push(String(train.no).split('|')[0]);
    const last = train.segments.filter(s => s.s.length).slice(-1)[0];
    return (train._info = {
        no: String(train.no), type: train.type, member: m.path, day: train._day || 0,
        label: parts.join(' ') || '列車', color, dest: String(last.s[last.s.length - 1]),
        coupled_with: train.coupled_with,
    });
}

// 方案 → 可傳回主程式的樣子：每段搭乘只附上實際坐到的路段（含通過站，畫運行圖用）
function pack(journey) {
    return { ...journey, legs: journey.legs.map(({ train, stops, ...leg }) => {
        const a = stops[0].out, b = stops[stops.length - 1].in;
        const pieces = [], segs = [];
        for (let k = a[0]; k <= b[0]; k++) {
            const seg = train.segments[k];
            if (seg.is_other || !seg.s.length) continue;
            const lo = k === a[0] ? a[1] : 0, hi = k === b[0] ? b[1] : seg.s.length - 1;
            if (hi <= lo) continue;
            const pts = [];
            for (let i = lo; i <= hi; i++) {
                if (i > lo) pts.push([seg.s[i], seg.t[i * 2]]);
                if (i < hi) pts.push([seg.s[i], seg.t[i * 2 + 1]]);
            }
            pieces.push({ segId: seg.id, pts });
            segs.push(seg);
        }
        // 跨公司的交界站在兩家各有一個 id，時刻相同時只算一站
        const count = stops.filter((s, i) => i > 0 && (i === 1 || s.arr - stops[i - 1].arr > 0.6 || s.sid === null)).length;
        return { ...leg, train: describe(train, segs), count, pieces };
    }) };
}

async function search(q) {
    const step = (text) => postMessage({ id: q.id, progress: text });
    const fresh = q.paths.some(p => !loaded.paths.has(p));
    if (fresh || loaded.date !== q.date) step('載入時刻表中…');
    await loadSystems(q.paths, q.config);
    const dep = q.mode === 'dep';
    const { minTransfer, maxTransfers } = q.options;
    let lo = 0, hi = 0, journeys = [], had = false;
    for (let extra = 0; ; extra++) {
        if (dep) hi = extra; else lo = -extra;
        // 上次查詢已經載入更多天就直接用
        const [l, h] = loaded.date === q.date && loaded.range ? loaded.range.split('|').map(Number) : [0, 0];
        if (dep && l === 0) hi = Math.max(hi, h);
        if (!dep && h === 0) lo = Math.min(lo, l);
        extra = Math.max(hi, -lo);
        const index = await loadDays(q.date, lo, hi, q.config);
        if (q.id !== latest) return null;
        const run = (k) => TransferSearch.searchIndex(index, q.from, q.to, {
            minTransfer, excluded: new Set(q.options.excluded), maxTransfers: k, minDep: lo * 1440,
        });
        const usable = () => journeys.filter(j => dep ? j.dep >= q.time : j.arr <= q.time).length;
        journeys = run(maxTransfers ?? USUAL_TRANSFERS);
        if (maxTransfers === null && !usable()) journeys = run(TransferSearch.MAX_TRANSFERS);
        const n = usable();
        if (n >= ENOUGH || had || extra >= MAX_EXTRA_DAYS) break;
        had = n > 0;
        step(`當天班次不足，接上${dep ? '隔天' : '前一天'}的時刻表…`);
    }
    return { journeys: journeys.map(pack) };
}

let queue = Promise.resolve();
onmessage = ({ data: q }) => {
    latest = q.id;
    // 一次只處理一筆；排隊中已經過期的直接略過
    queue = queue.then(async () => {
        if (q.id !== latest) return;
        try {
            const result = await search(q);
            if (result) postMessage({ id: q.id, ...result });
        } catch (e) {
            console.error('全國轉乘查詢失敗', e);
            loaded = { paths: new Set(), date: null, days: new Map(), range: null, index: null };
            postMessage({ id: q.id, error: String(e && e.message || e) });
        }
    });
};
