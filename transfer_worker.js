// ==========================================
// 🔁 全國轉乘查詢（背景執行）
//   主程式送來 { id, date, stops, stays, paths, mode, time, config, options }，回傳 { id, journeys, ... }。
//   stops 是依序的車站（起、經由…、迄），paths[i] 是第 i 段可能用到的公司，stays[i] 是到了 stops[i + 1] 後停留幾分鐘。
//   只載入 paths 指定的公司，以組合系統（core.js 的 setupComposite，prefix_ids 模式）拼成一份班表；
//   站 id 是「系統目錄名/原 id」，與全國路網圖相同。
//   當天到不了時逐日往後（查抵達時往前）接上別天的班表，時刻一律以查詢當天 0:00 起算的分鐘表示。
//   路網圖的等時圈（reach）也在這裡算，共用載入過的班表；只看單一系統時 config.scope 是該系統，不與全國的班表混用。
//   有經由站時每段各用一份班表（公司與日期都只取那段需要的），距離再遠也不必一次載入全國好幾天的車。
// ==========================================
importScripts('core.js' + location.search);

let topology = null, settings = null, timetable = [], holidaySet = new Set();

const MAX_EXTRA_DAYS = 3;      // 最多往後（往前）接幾天
const ENOUGH = 3;              // 符合時間條件的方案少於這個數，就多接一天看看
const USUAL_TRANSFERS = 8;     // 「不限」時先算到 8 次，真的沒有才算到上限
const WIDEN_COST = 40;         // 有經由站時，為了多列幾個方案最多再載入幾家公司的一天份班表

// 載入過的班表：{ paths, settings, topology, members, days: 第幾天 → { trains, before }, indexes: [{ range: [起, 迄], index }] }
let datasets = [], loadedDate = null;
const memberOf = new Map();    // 公司 → 設定（describe 用；各份班表的 composeMembers 不同）
let latest = 0;                // 最新的查詢編號：做到一半又有新的查詢就放棄舊的

const addDays = (date, n) => {
    const d = new Date(date + 'T00:00:00Z');
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
};

async function createDataset(paths, config) {
    settings = {
        prefix_ids: true, calendar_type: 'WEEKDAY_BITMAP', data_fetch_strategy: 'WEEKEND_FILE',
        compose: paths.map(path => ({ path })), station_links: {}, map_transfers: config.transfers,
        through: config.through, transfer_walk: config.transfer_walk,
    };
    if (config.holiday_calendar && !holidaySet.size) {
        const res = await fetchFile(config.holiday_calendar, { cache: 'no-cache' });
        if (res.ok) holidaySet = new Set(await res.json());
    }
    topology = await setupComposite(settings);
    composeMembers.forEach(m => memberOf.set(m.key, m));
    const set = { scope: config.scope, paths: new Set(paths), settings, topology, members: composeMembers, days: new Map(), indexes: [], failed: new Set() };
    datasets.push(set);
    return set;
}

// 含有這些公司、又最省事的班表：以「還要載入幾家 × 幾天」比較，都不划算就另開一份
async function pickDataset(paths, lo, hi, config) {
    const missing = (set) => {
        let n = 0;
        for (let d = lo; d <= hi; d++) if (!set.days.has(d)) n++;
        return n * set.paths.size;
    };
    const best = datasets.filter(set => set.scope === config.scope && paths.every(p => set.paths.has(p))).sort((a, b) => missing(a) - missing(b))[0];
    return best && missing(best) <= (hi - lo + 1) * paths.length ? best : createDataset(paths, config);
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

// lo..hi 這幾天的索引，並附上 lo 前一天跨夜開進來的車
async function loadDays(paths, date, lo, hi, config) {
    if (loadedDate !== date) datasets.forEach(set => { set.days.clear(); set.indexes = []; });
    loadedDate = date;
    const set = await pickDataset(paths, lo, hi, config);
    set.used = true;
    // 天數較多的索引也能用；反過來，做出新的就丟掉被它涵蓋的
    const within = (a, b) => a[0] >= b[0] && a[1] <= b[1];
    const ready = set.indexes.find(x => within([lo, hi], x.range));
    if (ready) return ready.index;
    // core.js 讀的是這幾個全域變數
    ({ settings, topology, members: composeMembers } = set);
    const overnight = (trains) => trains.filter(train => train.segments.some(seg => seg.t.some(t => t >= lo * 1440)));
    for (let d = lo; d <= hi; d++) {
        const alone = d === lo && !set.days.has(lo - 1);       // 前一天沒有載入：另外讀它的跨夜車
        if (set.days.has(d) && (!alone || set.days.get(d).before)) continue;
        const day = await fetchComposedDay(addDays(date, d), alone ? 'crossing' : 'none');
        day.failed.forEach(path => set.failed.add(path));
        set.days.set(d, { trains: prepare(day.today, d, config.filters),
                          before: alone ? overnight(prepare(day.yest || [], d - 1, config.filters)) : null });
    }
    timetable = set.days.has(lo - 1) ? overnight(set.days.get(lo - 1).trains) : set.days.get(lo).before;
    for (let d = lo; d <= hi; d++) timetable = timetable.concat(set.days.get(d).trains);
    const index = TransferSearch.createIndex({ topology, timetable, map_transfers: settings.map_transfers, transfer_walk: settings.transfer_walk });
    set.indexes = set.indexes.filter(x => !within(x.range, [lo, hi])).concat({ range: [lo, hi], index });
    return index;
}

// 顯示需要的資訊在這裡備齊：主程式沒有這些公司的設定檔
// segs：實際坐到的路段。各公司車種名稱不同的車（_type）依坐到的區間標示，顏色用上車那家的
function describe(train, segs) {
    const typed = segs && segs.filter(s => s._type);
    if (typed && typed.length) {
        const { _info, ...rest } = train;
        const kinds = distinctTypes(typed.map(s => s._type));
        const info = describe({ ...rest, type: typed[0]._type, _label: kinds.join('→'), _member: typed[0].id.split('/')[0] });
        return { ...info, type: train.type };
    }
    if (train._info) return train._info;
    const m = memberOf.get(train._member);
    const tc = m.settings.train_color || {};
    const color = (Object.values(tc).some(Array.isArray) ? tc : Object.assign({}, ...Object.values(tc)))[train.type] || null;
    const parts = [];
    if (m.settings.show_train_type !== false && train.type) parts.push(train._label || train.type);
    if (m.settings.label_prefix) parts.push(m.settings.label_prefix);      // 只有車次、沒有車種的系統（高鐵）：看得出是哪家的車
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

// 方案符不符合時間條件
const fits = (q) => (j) => (q.mode === 'dep' ? j.dep >= q.time : j.arr <= q.time);
const step = (q, text) => postMessage({ id: q.id, progress: text });

async function search(q) {
    const dep = q.mode === 'dep', [from, to] = q.stops, paths = q.paths[0];
    const { minTransfer, maxTransfers } = q.options, excluded = new Set(q.options.excluded);
    let lo = 0, hi = 0, journeys = [], had = false;
    step(q, '載入時刻表中…');
    for (let extra = 0; ; extra++) {
        if (dep) hi = extra; else lo = -extra;
        // 上次查詢已經載入更多天就直接用
        const set = loadedDate === q.date && datasets.find(x => x.scope === q.config.scope && paths.every(p => x.paths.has(p)));
        if (set) for (;;) {
            const next = dep ? hi + 1 : lo - 1;
            if (!set.days.has(next) || Math.abs(next) > MAX_EXTRA_DAYS) break;
            if (dep) hi = next; else lo = next;
        }
        extra = Math.max(hi, -lo);
        const index = await loadDays(paths, q.date, lo, hi, q.config);
        if (q.id !== latest) return null;
        const run = (k) => TransferSearch.searchIndex(index, from, to, { minTransfer, excluded, maxTransfers: k, minDep: lo * 1440 });
        const usable = () => journeys.filter(fits(q)).length;
        journeys = run(maxTransfers ?? USUAL_TRANSFERS);
        if (maxTransfers === null && !usable()) journeys = run(TransferSearch.MAX_TRANSFERS);
        const n = usable();
        if (n >= ENOUGH || had || extra >= MAX_EXTRA_DAYS) break;
        had = n > 0;
        step(q, `當天班次不足，接上${dep ? '隔天' : '前一天'}的時刻表…`);
    }
    return { journeys: journeys.map(pack) };
}

// 有經由站：先一段接一段找最早到得了的班次（查抵達則從最後一段往前找最晚出發的），決定每段要載入哪幾天；
// 再把各段串起來算出全程的方案（TransferSearch.searchChain）
async function searchVia(q) {
    const dep = q.mode === 'dep', n = q.paths.length;
    const { minTransfer, maxTransfers } = q.options, excluded = new Set(q.options.excluded);
    const stay = (i) => q.stays[i] || 0;           // 走完第 i 段之後停留多久
    const days = [];                               // 各段的 [lo, hi]
    let clock = q.time, transfers = n - 1;
    for (let c = 0; c < n; c++) {
        const i = dep ? c : n - 1 - c;
        step(q, `第 ${i + 1}／${n} 段　${q.names[i]} → ${q.names[i + 1]} 搜尋中…`);
        let lo = Math.floor(clock / 1440), hi = lo, best = null;
        for (let extra = 0; !best && extra <= MAX_EXTRA_DAYS; extra++) {
            if (dep) hi = Math.floor(clock / 1440) + extra; else lo = Math.floor(clock / 1440) - extra;
            const index = await loadDays(q.paths[i], q.date, lo, hi, q.config);
            if (q.id !== latest) return null;
            for (const k of maxTransfers === null ? [USUAL_TRANSFERS, TransferSearch.MAX_TRANSFERS] : [maxTransfers]) {
                if (best) break;
                for (const j of TransferSearch.searchIndex(index, q.stops[i], q.stops[i + 1], { minTransfer, excluded, maxTransfers: k, minDep: lo * 1440 }))
                    if (dep ? j.dep >= clock && (!best || j.arr < best.arr) : j.arr <= clock && (!best || j.dep > best.dep)) best = j;
            }
        }
        if (!best) return { journeys: [], failed: i };
        days[i] = [lo, hi];
        transfers += best.transfers;
        clock = dep ? best.arr + stay(i) : best.dep - (i ? stay(i - 1) : 0);
    }

    step(q, '組合各段的班次…');
    const k = maxTransfers ?? Math.min(Math.max(transfers, USUAL_TRANSFERS), TransferSearch.MAX_CHAIN);
    for (let widened = false; ; widened = true) {
        const chain = [];
        for (let i = 0; i < n; i++) {
            chain.push({ idx: await loadDays(q.paths[i], q.date, ...days[i], q.config), from: q.stops[i], to: q.stops[i + 1], stay: stay(i) });
            if (q.id !== latest) return null;
        }
        const journeys = TransferSearch.searchChain(chain, { minTransfer, excluded, maxTransfers: k, minDep: days[0][0] * 1440 });
        const usable = journeys.filter(fits(q)).length;
        // 方案太少：離出發（查抵達則是離終點）較遠的各段多接一天，讓晚一點的班次也接得下去
        const later = days.map((_, i) => i).filter(i => (dep ? i > 0 : i < n - 1));
        const cost = later.reduce((sum, i) => sum + q.paths[i].length, 0);
        if (widened || usable >= ENOUGH || (usable && cost > WIDEN_COST)) return { journeys: journeys.map(pack) };
        step(q, `班次較少，接上${dep ? '隔天' : '前一天'}的時刻表…`);
        later.forEach(i => { days[i][dep ? 1 : 0] += dep ? 1 : -1; });
    }
}

// 等時圈：{ reach: true, id, date, time, limit, from, systems, config } → 各站最早抵達時刻與跑過的區間（TransferSearch.reachFrom）
async function reach(q) {
    step(q, '載入時刻表中…');
    const index = await loadDays(q.systems, q.date, 0, Math.floor((q.time + q.limit) / 1440), q.config);
    if (q.id !== latest) return null;
    // 有公司的班表沒載到：告訴使用者圖不完整，而且不留著，下次重新載入
    const failed = [...new Set(datasets.filter(set => set.used).flatMap(set => [...set.failed]))];
    if (failed.length) datasets = [];
    const { stations, hops } = TransferSearch.reachFrom(index, q.from, q.time, q.limit);
    return { failed, hops, stations: stations.map(({ train, pos, ...r }) => {
        if (!train) return r;
        const segs = train.segments.slice(pos[0], pos[1] === null ? undefined : pos[1] + 1).filter(s => !s.is_other && s.s.length);
        return { ...r, label: describe(train, segs).label };
    }) };
}

let queue = Promise.resolve();
onmessage = ({ data: q }) => {
    latest = q.id;
    // 一次只處理一筆；排隊中已經過期的直接略過
    queue = queue.then(async () => {
        if (q.id !== latest) return;
        try {
            datasets.forEach(set => { set.used = false; });
            const result = await (q.reach ? reach(q) : q.paths.length > 1 ? searchVia(q) : search(q));
            if (result) datasets = datasets.filter(set => set.used);       // 只留這次用到的，釋放記憶體
            if (result) postMessage({ id: q.id, ...result });
        } catch (e) {
            console.error('全國轉乘查詢失敗', e);
            datasets = [];
            postMessage({ id: q.id, error: String(e && e.message || e) });
        }
    });
};
