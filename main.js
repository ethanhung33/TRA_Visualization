// ==========================================
// 1. DOM 元素綁定與全域變數
// ==========================================
const canvas = document.getElementById('diaCanvas');
const ctx = canvas.getContext('2d');

// UI 控制項
let currentRouteView = ""; // 🌟 改成空字串，動態指派
const trainTypeContainer = document.getElementById('train-type-container');
const btnAllTrains = document.getElementById('btn-all-trains');
const btnNoTrains = document.getElementById('btn-no-trains');

// 🌟 就是漏了這一行！用來抓取 HTML 裡的太陽按鈕
const btnTheme = document.getElementById('btn-theme');

const CONFIG = {
    paddingLeft: 120,   // 🌟 從 100~200 縮減到 60 (剛好夠 0:00 線跟標籤的空間)
    paddingTop: 50,
    scaleX: 1.0,
    scaleY: 1.0
};
const SIDE_MARGIN = 150; // 🌟 這是你想要的「左右留白」寬度，數值越大留白越多
const TOTAL_MINUTES = 1560; // 26 小時

let renderFrame = null;

// 資料狀態
let topology = null;
let timetable = [];
let lookupY = {}; 
let sliceLinks = new Set(); // "a|b"：第 a、b 段在交會站相接（見 drawGrid）
let loopKm = 0;      // 台灣環島一圈的總公里數
let loopHeight = 0;  // 環島一圈在畫布上的像素高度
let globalStationMap = {};
let junctionCache = {};

let camera = { x: 0, y: 0 };

let stationCoords = [];

let selectedTrain = null;
let hoveredTrain = null;
let selectedStation = null; // 加在 let selectedTrain = null; 旁邊
let hoveredStation = null;

let cachedPartnerIds = new Set();
let cachedStationChainSet = null;

let availableDates = [];
let holidaySet = new Set();   // 國定假日（settings.holiday_calendar）
let currentDate = "";

// 🌟 還有這兩個主題狀態的變數也要確保有宣告到
let settings = null;        
let isDarkMode = true;      

// ... (往下繼續是你原本的程式碼) ...
// 視角與過濾狀態 
let activeTrainTypes = new Set(); 

let currentSystemPath = "";

let renderIntervalId = null;

let isThemeBound = false; // 🌟 新增：用來記錄主題按鈕是不是已經綁定過了

let isInteractionsBound = false; // 🌟 新增：紀錄互動事件是否已綁定

let isHomeBound = false; // 全域變數

// ==========================================
// 🌟 台日異體字與漢字轉換字典
// ==========================================
const KANJI_MAP = {
    '臺': '台',   // 台臺互通
    '関': '關',   // 関西、関東
    '静': '靜',   // 静岡
    '広': '廣',   // 広島
    '沢': '澤',   // 軽井沢、金沢
    '浜': '濱',   // 浜松、横浜
    '鉄': '鐵',   // 電鉄
    '豊': '豐',   // 豊橋
    '姫': '姬',   // 姫路
    '桜': '櫻',   // 桜島
    '渋': '澀',   // 渋谷
    '条': '條',   // 九条
    '乗': '乘',   // 乗車
    '気': '氣',   // 電気
    '区': '區',   // 都区内
    '国': '國',   // 国鉄
    '嶋': '島',   // 異體字
    '徳': '德',   // 德山
    '戸': '戶',   // 神戸
    '満': '滿',   // 天満
    '応': '應',   // 天応
    '莱': '萊',   // 蓬萊

    // 以下為比對全部 topology 的 3,704 個實際站名後補上的（只收真的用到的字）
    '内': '內',   // 上米内、いわて沼宮内
    '瀬': '瀨',   // 三瀬、京ケ瀬
    '郷': '鄉',   // 三郷、上郷
    '温': '溫',   // ○○温泉（30 個站名）
    '滝': '瀧',   // 大滝、大滝温泉
    '横': '橫',   // 新横浜、会津横田
    '塩': '鹽',   // 塩尻、会津塩沢
    '蔵': '藏',   // 武蔵小杉、六地蔵
    '会': '會',   // 会津若松、会津坂下
    '辺': '邊',   // 京田辺、北野辺地
    '黒': '黑',   // 目黒、黒磯
    '総': '總',   // 上総一ノ宮、下総中山
    '稲': '稻',   // 稲毛、伏見稲荷
    '亀': '龜',   // 亀戸、上総亀山
    '学': '學',   // 学園前、和歌山大学前
    '芸': '藝',   // 安芸津、安芸中野
    '竜': '龍',   // 竜ケ崎市、九頭竜湖
    '荘': '莊',   // 丹荘、武庫之荘
    '軽': '輕',   // 津軽新城、奥津軽いまべつ
    '与': '與',   // 与野、北与野
    '巣': '巢',   // 巣鴨、北鴻巣
    '万': '萬',   // 万座・鹿沢口、万石浦
    '曽': '曾',   // 曽根、湯檜曽
    '楽': '樂',   // 有楽町、偕楽園
    '栄': '榮',   // 中野栄、小田栄
    '児': '兒',   // 児島、児玉
    '円': '圓',   // 高円寺、円町
    '峡': '峽',   // 保津峡、長門峡
    '帯': '帶',   // 帯解、帯織
    '黄': '黃',   // 黄檗、黄金
    '穂': '穗',   // 穂高、播州赤穂
    '発': '發',   // 新発田、西新発田
    '寿': '壽',   // 恵比寿、久寿川
    '恵': '惠',   // 恵比寿、恵我ノ荘
    '観': '觀',   // 観月橋、中山観音
    '検': '檢',   // 検見川浜、新検見川
    '薬': '藥',   // 薬水、越前薬師
    '渕': '淵',   // 和渕、赤渕
    '両': '兩',   // 両国
    '実': '實',   // 豊実
    '斎': '齋',   // 斎宮
    '挟': '挾',   // 文挟（JR 東日本官方時刻表寫作舊字體「文挾」）
    '覚': '覺',   // 明覚
    '続': '續',   // 末続
    '緑': '綠',   // 緑井
    '舎': '舍',   // 吉舎
    '礼': '禮',   // 礼拝
    '誉': '譽',   // 誉田
    '嶽': '岳',   // 御嶽（異體→常用，同 嶋→島）
};

/**
 * 將字串進行正規化，把日文漢字或異體字統一轉為標準繁體字，並轉為小寫
 */
function normalizeText(text) {
    if (!text) return "";
    let result = text;
    // 遍歷字典，將所有字串內的異體字無差別替換為標準字
    for (let jp in KANJI_MAP) {
        let tw = KANJI_MAP[jp];
        result = result.split(jp).join(tw);
    }
    return result.toLowerCase();
}

// 🌟 事件代理：這輩子只綁定一次，且無論 UI 怎麼重刷都有效
document.addEventListener('click', (e) => {
    // 透過 ID 判斷點擊的是哪一個系統按鈕 (請確認你首頁按鈕的 ID 是這兩個)
    if (e.target.id === 'btn-tra') {
        init('data/Taiwan/TRA/');
    } else if (e.target.id === 'btn-hsr') {
        init('data/Taiwan/HSR/');
    }
});

// ==========================================
// 🌍 系統專屬時區轉換器 (Timezone Adapter)
// ==========================================
// 有夏令時間的地區在 setting.json 寫 timezone（IANA 名稱，如 "Europe/Amsterdam"），載入時換算成目前的時差
function currentTimezoneOffset(timezone) {
    const now = new Date();
    now.setMilliseconds(0);
    const part = Object.fromEntries(new Intl.DateTimeFormat('en-US', {
        timeZone: timezone, hourCycle: 'h23', year: 'numeric', month: 'numeric', day: 'numeric',
        hour: 'numeric', minute: 'numeric', second: 'numeric'
    }).formatToParts(now).map(p => [p.type, Number(p.value)]));
    return (Date.UTC(part.year, part.month - 1, part.day, part.hour, part.minute, part.second) - now) / 3600000;
}

// 系統當地的今天。只有寫了 timezone 的系統換算，其餘沿用裝置日期
function systemToday() {
    const d = settings?.timezone ? new Date(Date.now() + settings.timezone_offset * 3600000) : new Date();
    const [y, m, day] = settings?.timezone ? [d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()]
        : [d.getFullYear(), d.getMonth(), d.getDate()];
    return `${y}-${String(m + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
}

function getCurrentSystemMinutes(offset = settings?.timezone_offset) {
    const now = new Date();

    // 防呆：如果 json 沒寫時區，就乖乖用使用者的本地裝置時間
    if (offset === undefined) {
        return now.getHours() * 60 + now.getMinutes();
    }

    // 1. 抓出絕對標準的 UTC 世界協調時間 (總分鐘數)
    let utcMinutesTotal = now.getUTCHours() * 60 + now.getUTCMinutes();

    // 2. 加上該系統專屬的時區偏移量 (例如日本是 +9，9 * 60 = 540 分鐘)
    let systemMinutes = utcMinutesTotal + (offset * 60);

    // 3. 處理跨日問題，保證數值完美落在 0 ~ 1439 的區間內循環
    return ((systemMinutes % 1440) + 1440) % 1440;
}

// ==========================================
// 🌟 全域變數：純停靠次數權重 (防交會站重複計算版)
// ==========================================
window.globalStationWeights = {};

function calculateStationWeights() {
    window.globalStationWeights = {};
    if (!timetable) return;

    timetable.forEach(train => {
        if (!train.segments) return;

        // 🌟 準備一個袋子 (Set)，用來記錄這班車「已經給過分數」的車站
        let countedStations = new Set();

        train.segments.forEach(seg => {
            for (let i = 0; i < seg.s.length; i++) {
                // v !== 2 代表這站有停靠
                if (seg.v[i] !== 2) {
                    let stId = String(seg.s[i]);
                    
                    // 🌟 核心防護：如果這班車「還沒」幫這個站加過分，才加分！
                    if (!countedStations.has(stId)) {
                        // 單純計數：每停一班車就 +1 分
                        window.globalStationWeights[stId] = (window.globalStationWeights[stId] || 0) + 1;
                        
                        // 登記：這班車已經給過這個站分數了，下次同班車再看到它(跨線交會)就不給了！
                        countedStations.add(stId); 
                    }
                }
            }
        });
    });
}


// ==========================================
// 2. 核心換算函式
// ==========================================
function timeToX(minutes) {
    return CONFIG.paddingLeft + (minutes * CONFIG.scaleX);
}

function getCircularCopyRange(loopH, vTop, vBottom) {
    if (!(loopH > 0)) return { copyStart: -1, copyEnd: 1 };
    const cStart = Math.floor((vTop - CONFIG.paddingTop - loopH) / loopH);
    const cEnd   = Math.ceil((vBottom - CONFIG.paddingTop - loopH) / loopH);
    return { copyStart: cStart - 1, copyEnd: cEnd + 1 };
}

// ==========================================
// 🌟 智慧路線整理器：自動判斷交會站並翻轉方向
// ==========================================
function getProcessedSegments(selectedSegments, topology) {
    // 1. 先把所有路線的車站名單抓出來
    let segmentsData = selectedSegments.map(segInput => {
        let segId = typeof segInput === 'string' ? segInput : segInput.id;
        let seg = topology.segments.find(s => s.id === segId);
        if (!seg) return null;
        
        let stations = [...seg.stations];
        let userReversed = false;
        
        // 處理區間截取
        if (typeof segInput === 'object') {
            let sIdx = 0, eIdx = seg.stations.length - 1;
            // 路網圖選線的切片直接給索引 from/to：山手線等環狀路段首尾同站，用站名/ID 找會找到第一個
            if (Number.isInteger(segInput.from)) sIdx = segInput.from;
            else if (segInput.start) sIdx = seg.stations.findIndex(st => st.name === segInput.start || st.id === segInput.start);
            if (Number.isInteger(segInput.to)) eIdx = segInput.to;
            else if (segInput.end) eIdx = seg.stations.findIndex(st => st.name === segInput.end || st.id === segInput.end);
            
            if (sIdx !== -1 && eIdx !== -1) {
                stations = seg.stations.slice(Math.min(sIdx, eIdx), Math.max(sIdx, eIdx) + 1);
                if (sIdx > eIdx) { stations.reverse(); userReversed = true; }
            }
        }
        // fixed（選用）：方向已經排好，不要自動翻轉
        // gap（選用，km）：與前一段之間留的空白，用在換到不同車站時（岐阜 → 名鉄岐阜）
        // scale（選用）：這段的縱向比例，1 = 照里程（balanceScales 算出）
        // separateTrack：拓樸路段的 separate_track，只算真的走這段軌道的車（見 CLAUDE.md）
        return { segId, stations, userReversed: userReversed || !!segInput.fixed, gap: segInput.gap || 0, scale: segInput.scale || 1, separateTrack: !!seg.separate_track };
    }).filter(Boolean);


    let isCircular = false;
    if (settings && settings.view_presets) {
        for (let key in settings.view_presets) {
            if (settings.view_presets[key].lines === selectedSegments) {
                if (settings.view_presets[key].view_type === "CIRCULAR") {
                    isCircular = true;
                }
                break;
            }
        }
    }

    if (isCircular) {
        // 如果這個環狀線剛好是由「2 條路線」組成
        if (segmentsData.length === 2) {
            let seg1 = segmentsData[0].stations;
            let seg2 = segmentsData[1].stations;
            
            let tailOfFirst = seg1[seg1.length - 1].id;
            let headOfSecond = seg2[0].id;
            
            // 比較第一段的尾巴跟第二段的頭
            if (tailOfFirst !== headOfSecond) {
                // 不一樣！啟動自我修復：把第二段反轉
                segmentsData[1].stations.reverse();
            }
        }
        // 處理完畢，直接回傳，跳過下方容易錯亂的直線翻轉演算法
        return segmentsData; 
    }

    // 2. 自動判斷是否需要翻轉
    for (let i = 0; i < segmentsData.length; i++) {
        if (segmentsData[i].userReversed) continue; // 使用者已手動翻轉，不干涉

        if (i < segmentsData.length - 1) {
            // 如果有下一條線，看交會站在哪
            let curr = segmentsData[i].stations;
            let next = segmentsData[i+1].stations;
            // 頭尾已經接好就不必翻（6 字形的大江戸線：兩段有兩個共同站，只看第一個會誤判）
            if (curr[curr.length - 1].id === next[0].id) continue;
            let commonIdx = curr.findIndex(st => next.some(nst => nst.id === st.id));
            
            // 如果交會站在前半段，代表這條線背對著下一條線，轉頭！
            if (commonIdx !== -1 && commonIdx < curr.length / 2) curr.reverse();
            
        } else if (i > 0) {
            // 如果是最後一條線，看上一條線的最後一站
            let curr = segmentsData[i].stations;
            let prevLast = segmentsData[i-1].stations[segmentsData[i-1].stations.length - 1];
            let commonIdx = curr.findIndex(st => st.id === prevLast.id);
            
            // 如果交會站在後半段，必須轉頭把交會站接到前面！
            if (commonIdx !== -1 && commonIdx >= curr.length / 2) curr.reverse();
        }
    }
    return segmentsData;
}

// 跨公司的臨時路線：站距差很多時（新幹線 30 km、在來線 1～4 km），照里程畫會把在來線擠成一條。
// 各系統的平均站距由小到大排，相差 5 倍以上的地方分成疏密兩群，疏的那群縮短到平均站距為密的 3 倍；沒有這種落差就不動。
// 結果寫在切片的 scale。segments 是全國路網的路段（id 為「系統目錄名/路段」），傳回縮放後的總里程
const SPARSE_RATIO = 5, SPARSE_KEEP = 3;
const MIN_HOP_SHARE = 0.025, MIN_RUN_SHARE = 0.1;   // 有縮放時，連續搭同一家的區間每站至少佔總高 2.5%（最多補到 10%）
function balanceScales(slices, segments) {
    const parts = slices.map(sl => {
        const st = segments.find(s => s.id === sl.id).stations;
        return { sl, system: sl.id.split('/')[0], km: Math.abs(st[sl.to].km - st[sl.from].km), hops: Math.abs(sl.to - sl.from) };
    });
    const total = () => parts.reduce((sum, p) => sum + p.km * (p.sl.scale || 1), 0);
    const spacing = (list) => list.reduce((n, p) => n + p.km, 0) / Math.max(list.reduce((n, p) => n + p.hops, 0), 1);
    const systems = [...new Set(parts.map(p => p.system))]
        .map(system => { const own = parts.filter(p => p.system === system); return { own, gap: spacing(own) }; })
        .sort((a, b) => a.gap - b.gap);
    const cut = systems.findIndex((x, i) => i > 0 && systems[i - 1].gap > 0 && x.gap >= systems[i - 1].gap * SPARSE_RATIO);
    if (cut === -1) return total();

    const dense = spacing(systems.slice(0, cut).flatMap(x => x.own));
    systems.slice(cut).forEach(x => x.own.forEach(p => { p.sl.scale = dense * SPARSE_KEEP / x.gap; }));

    const runs = [];
    parts.forEach((p, i) => {
        if (i && parts[i - 1].system === p.system) runs[runs.length - 1].push(p);
        else runs.push([p]);
    });
    const all = total();
    runs.forEach(run => {
        const height = run.reduce((n, p) => n + p.km * (p.sl.scale || 1), 0);
        const least = all * Math.min(run.reduce((n, p) => n + p.hops, 0) * MIN_HOP_SHARE, MIN_RUN_SHARE);
        if (height > 0 && height < least) run.forEach(p => { p.sl.scale = (p.sl.scale || 1) * least / height; });
    });
    return total();
}


// ==========================================
// 繪製背景網格 (攤平展開版)
// ==========================================
function drawGrid(viewKey, layer = 'all') {
    lookupY = {}; 
    let currentAccumulatedKm = 0; 

    // 🌟 新增：找出目前的最高權重，當作比例尺基準
    let maxWeight = 1; 
    if (topology && topology.segments) {
        topology.segments.forEach(seg => {
            seg.stations.forEach(st => {
                if (st.weight > maxWeight) maxWeight = st.weight;
            });
        });
    }

    let presetKey = viewKey; 
    let selectedSegments = settings?.view_presets?.[presetKey]?.lines || [];
    let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";

    if (selectedSegments.length === 0) return; 

    // 1. 整理唯一車站
    let uniqueStations = [];
    let segmentsData = getProcessedSegments(selectedSegments, topology);

    segmentsData.forEach((data, sliceIdx) => {
        let stationsToDraw = data.stations;
        let segId = data.segId;

        let segMaxKm = 0;
        let startKm = stationsToDraw[0].km; 
        currentAccumulatedKm += data.gap;

        stationsToDraw.forEach((st, stIdx) => {
            let relativeKm = Math.abs(st.km - startKm) * data.scale; 
            let absoluteKm = currentAccumulatedKm + relativeKm;
            let yPos = absoluteKm * CONFIG.scaleY;

            if (!lookupY[st.id]) lookupY[st.id] = [];
            
            let lastOpt = lookupY[st.id][lookupY[st.id].length - 1];
            if (!lastOpt || Math.abs(lastOpt.y - yPos) > 1.0) {
                // slices：這個位置屬於哪幾段（交會站同時屬於前後兩段），列車相鄰兩站要同屬一段（或相接的兩段）才連線
                lookupY[st.id].push({ y: yPos, segId: segId, slices: [sliceIdx], at: [] }); 
                const entry = { id: st.id, name: st.name, baseY: yPos, weight: st.weight || 0 };
                uniqueStations.push(entry);
                lookupY[st.id][lookupY[st.id].length - 1].entry = entry;
            } else if (!lastOpt.slices.includes(sliceIdx)) {
                lastOpt.slices.push(sliceIdx);
            }
            // 順著車排的圖：那班車的停靠站，站名優先印出來
            if (selectedSegments[sliceIdx]?.stops?.includes(st.id)) lookupY[st.id][lookupY[st.id].length - 1].entry.stop = true;
            // at：[段, 在段內的順位, 里程]，供 canBridge 判斷兩站在圖上是否相鄰。
            // separate_track 的段不記：走別條路的車（經新函館北斗的特急）不可連過藤城支線
            if (!data.separateTrack) lookupY[st.id][lookupY[st.id].length - 1].at.push([sliceIdx, stIdx, st.km]);
            if (relativeKm > segMaxKm) segMaxKm = relativeKm;
        });
        currentAccumulatedKm += segMaxKm; 
    });

    loopKm = currentAccumulatedKm;
    loopHeight = loopKm * CONFIG.scaleY;

    // 環狀線首尾接縫：同一站在 y=0 與 y=一圈 各有一個位置，兩者視為同一處
    if (isCircular) {
        for (let id in lookupY) {
            let opts = lookupY[id];
            let head = opts.find(o => Math.abs(o.y) <= 1.0);
            let tail = opts.find(o => Math.abs(o.y - loopHeight) <= 1.0);
            if (head && tail && head !== tail) {
                let merged = [...new Set([...head.slices, ...tail.slices])];
                head.slices = merged;
                tail.slices = merged;
                head.at = tail.at = [...head.at, ...tail.at];
            }
        }
    }

    // 相接的兩段：快車不停交會站時（如近鐵名張→津不停伊勢中川），相鄰兩站會分屬前後兩段，仍應連線
    sliceLinks = new Set();
    for (let id in lookupY) {
        lookupY[id].forEach(o => o.slices.forEach(a => o.slices.forEach(b => { if (a !== b) sliceLinks.add(a + '|' + b); })));
    }

    // ==========================================
    // 🌟 核心修復：把 initCanvas('diaCanvas', 'canvas-wrapper') 刪掉！
    // 畫布尺寸已經在 init() 和 resize() 處理好了，不准在這裡一直重設！
    // ==========================================
    
    const wrapper = document.getElementById('canvas-wrapper');
    const wrapperW = wrapper.clientWidth;
    const wrapperH = wrapper.clientHeight;

    const viewTop = camera.y - 100;
    const viewBottom = camera.y + wrapperH + 100; 
    const viewLeft = camera.x - 100;
    const viewRight = camera.x + wrapperW + 100;

    ctx.save();
    ctx.translate(-camera.x, -camera.y);

    // ... (下面維持你原本的畫橫線、畫時間標籤的迴圈邏輯) ...

    const { copyStart, copyEnd } = isCircular
        ? getCircularCopyRange(loopHeight, viewTop, viewBottom)
        : { copyStart: 0, copyEnd: 0 };

    const offsetForCopy = (copy) => isCircular ? ((copy * loopHeight) + CONFIG.paddingTop + loopHeight) : CONFIG.paddingTop;

    // ==========================================
    // 🌟 核心邏輯：全域排序與空間競爭 (Greedy Label Placement)
    // 所有環狀複本一起競爭：否則一圈的尾端（八堵）與下一圈的開頭（七堵）各算各的，站名會疊在一起
    // ==========================================
    // 1. 抓出畫面上的車站，並注入我們剛才算好的「全域權重」
    let labelCandidates = [];
    for (let copy = copyStart; copy <= copyEnd; copy++) {
        let offsetY = offsetForCopy(copy);
        uniqueStations.forEach((st, idx) => {
            let y = st.baseY + offsetY;
            if (y < viewTop - 20 || y > viewBottom + 20) return;
            labelCandidates.push({
                key: `${copy}:${idx}`,
                y: y,
                baseY: st.baseY,
                weight: st.stop ? Infinity : window.globalStationWeights[String(st.id)] || 0
            });
        });
    }

    // 2. 全域排序：權重由大到小！(確保含金量最高的大站優先處理)
    labelCandidates.sort((a, b) => (a.weight === b.weight ? a.y - b.y : b.weight - a.weight));

    let drawnYList = [];
    const MIN_SPACING = 18; // 🌟 容許的最小垂直距離
    let showLabelSet = new Set();

    // 3. 依序放入：大站先選位，後面的小站如果發現位子被大站佔走(相撞)，就乖乖隱藏
    labelCandidates.forEach(cand => {
        let isCollision = drawnYList.some(drawnY => Math.abs(drawnY - cand.y) < MIN_SPACING);
        if (!isCollision) {
            drawnYList.push(cand.y);
            showLabelSet.add(cand.key);
        }
    });
    // ==========================================

    for (let copy = copyStart; copy <= copyEnd; copy++) {
        let offsetY = offsetForCopy(copy);

        ctx.font = "bold 16px 'GlowSans', sans-serif";
        ctx.textBaseline = "middle";

        uniqueStations.forEach((st, idx) => {
            let y = st.baseY + offsetY;
            if (y < viewTop || y > viewBottom) return;

            // --- 畫背景橫線 (小站雖然字隱形，但橫線軌道還是要畫出來) ---
            if (layer === 'lines' || layer === 'all') {
                let isHovered = (st.id === hoveredStation);
                let isSelected = (st.id === selectedStation);

                if (isSelected) {
                    ctx.strokeStyle = "#FFD700";
                    ctx.lineWidth = 2.0;
                } else if (isHovered) {
                    ctx.strokeStyle = isDarkMode ? "#555555" : "#D0D0D0";
                    ctx.lineWidth = 1.5;
                } else {
                    ctx.strokeStyle = isDarkMode ? "#333333" : "#E0E0E0";
                    ctx.lineWidth = 1.0;
                }

                ctx.beginPath();
                ctx.moveTo(CONFIG.paddingLeft, y);
                ctx.lineTo(CONFIG.paddingLeft + (1560 * CONFIG.scaleX), y);
                ctx.stroke();
            }

            // --- 🌟 左右雙向懸浮站名 ---
            if (layer === 'labels' || layer === 'all') {
                
                // 🌟 檢查剛剛的生存戰，如果小站被大站擠掉了，就不印字直接跳過！
                if (!showLabelSet.has(`${copy}:${idx}`)) return;

                let maskBg = isDarkMode ? "rgba(0, 0, 0, 0.75)" : "rgba(255, 255, 255, 0.85)";
                let textColor = isDarkMode ? "#FFFFFF" : "#000000";
                let textWidth = ctx.measureText(st.name).width;

                // --- 左側站名 ---
                let labelXLeft = Math.max(0, camera.x + 10); 
                ctx.fillStyle = maskBg;
                ctx.fillRect(labelXLeft - 5, y - 12, textWidth + 10, 24);
                ctx.fillStyle = textColor;
                ctx.textAlign = "left";
                ctx.fillText(st.name, labelXLeft, y);

                // --- 右側站名（永遠在 viewport 右緣，與左側對稱）---
                let maxGridRight = CONFIG.paddingLeft + (1560 * CONFIG.scaleX) + 50; 
                let labelXRight = Math.min(camera.x + wrapperW - 10, maxGridRight);
                ctx.fillStyle = maskBg;
                ctx.fillRect(labelXRight - textWidth - 5, y - 12, textWidth + 10, 24);
                ctx.fillStyle = textColor;
                ctx.textAlign = "right";
                ctx.fillText(st.name, labelXRight, y);
            }
        });
    }

    ctx.font = "bold 18px 'GlowSans', sans-serif";
    ctx.textAlign = "center";

    // --- 🌟 上下雙向懸浮時間軸 (智慧邊界版) ---
    let routeStartY = CONFIG.paddingTop;
    let routeEndY = CONFIG.paddingTop + loopHeight;

    // 🌟 核心防護：限制垂直線不要畫到外太空！如果是短路線，線條就只畫到最後一站。
    let lineTop = isCircular ? viewTop : Math.max(viewTop, routeStartY - 20);
    let lineBottom = isCircular ? viewBottom : Math.min(viewBottom, routeEndY + 20);

    // ==========================================
    // 🌟 1. 智慧比例尺：根據目前的 X 軸縮放比例，決定時間文字的間距
    // ==========================================
    let textInterval = 60; // 預設每 60 分鐘標示一次
    
    // 如果 10 分鐘的物理像素寬度大於 60px，代表放得夠大，可以每 10 分鐘印一次！
    if (CONFIG.scaleX * 10 > 60) {
        textInterval = 10;
    } 
    // 如果稍微放大，容納得下 30 分鐘的間隔，就印 30 分鐘
    else if (CONFIG.scaleX * 30 > 50) {
        textInterval = 30;
    }

    for (let m = 0; m <= 1560; m += 10) {
        let x = timeToX(m);
        if (x < viewLeft - 50 || x > viewRight + 50) continue; 

        let isHourLine = (m % 60 === 0);

        // --- 畫背景直線 ---
        if (layer === 'lines' || layer === 'all') {
            ctx.beginPath();
            if (isHourLine) {
                ctx.strokeStyle = isDarkMode ? "#888888" : "#777777";
                ctx.lineWidth = 2.0;
            } else {
                ctx.setLineDash([3, 5]);
                ctx.strokeStyle = isDarkMode ? "#444444" : "#DDDDDD";
                ctx.lineWidth = 1.2;
            }

            ctx.moveTo(x, lineTop);                 
            ctx.lineTo(x, lineBottom);     
            ctx.stroke();
            ctx.setLineDash([]); 
        }

        // --- 🌟 上下時間標籤 ---
        if (layer === 'labels' || layer === 'all') {
            
            // 🌟 2. 判斷這個分鐘數是否符合我們算好的間距 (textInterval)
            if (m % textInterval === 0) {
                
                let displayHour = Math.floor(m / 60);
                let displayMin = m % 60;
                
                // 格式化時間 (例如 17:00, 17:10)
                let mm = displayMin.toString().padStart(2, '0');
                let timeStr = `${displayHour}:${mm}`;
                
                // 🌟 3. 視覺層次區分：整點字體大一點，十分鐘字體稍微小一點
                if (isHourLine) {
                    ctx.font = "bold 18px 'GlowSans', sans-serif";
                } else {
                    ctx.font = "bold 14px 'GlowSans', sans-serif";
                }
                
                let textColor = isDarkMode ? "#FFFFFF" : "#000000";

                let labelYTop = isCircular ? Math.max(CONFIG.paddingTop - 25, camera.y + 30) : Math.max(routeStartY - 25, Math.min(camera.y + 30, routeEndY));
                let labelYBottom = isCircular ? camera.y + wrapperH - 30 : Math.min(camera.y + wrapperH - 30, routeEndY + 30);

                ctx.textAlign = "center";      
                ctx.textBaseline = "middle";   
                ctx.lineWidth = 4;             
                ctx.strokeStyle = isDarkMode ? "#000000" : "#FFFFFF"; 

                // 畫頂部
                ctx.strokeText(timeStr, x, labelYTop);  
                ctx.fillStyle = textColor;
                ctx.fillText(timeStr, x, labelYTop);    

                // 畫底部
                ctx.strokeText(timeStr, x, labelYBottom); 
                ctx.fillStyle = textColor;
                ctx.fillText(timeStr, x, labelYBottom);   
            }
        }
    }
    ctx.restore(); 
}

// ==========================================
// 🌟 嚴謹尋路器：嚴格綁定 Line ID，拒絕張冠李戴
// ==========================================
function getJunction(st1_id, st2_id, line1_id, line2_id) {
    let cacheKey = `${st1_id}-${st2_id}-${line1_id}-${line2_id}`;
    if (junctionCache[cacheKey] !== undefined) return junctionCache[cacheKey];

    let seg1 = topology.segments.find(s => s.id === line1_id);
    let seg2 = topology.segments.find(s => s.id === line2_id);
    if (!seg1 || !seg2) return null;

    // 1. 尋找「直接交會站」
    let ids1 = seg1.stations.map(st => st.id);
    let junc = seg2.stations.find(st => ids1.includes(st.id));
    if (junc) {
        let result = { type: 'direct', id: junc.id };
        junctionCache[cacheKey] = result;
        return result;
    }

    // 2. 尋找 1-Hop 橋接路線 (例如 名古屋線 -> [大阪線] -> 難波線)
    for (let bridge of topology.segments) {
        if (bridge.id === line1_id || bridge.id === line2_id) continue;
        
        let bridgeIds = bridge.stations.map(st => st.id);

        let junc1 = seg1.stations.find(st => bridgeIds.includes(st.id));
        let junc2 = seg2.stations.find(st => bridgeIds.includes(st.id));

        if (junc1 && junc2) {
            let result = { type: 'bridge', line: bridge.id, junc1: junc1.id, junc2: junc2.id };
            junctionCache[cacheKey] = result;
            return result;
        }
    }

    junctionCache[cacheKey] = null;
    return null;
}

// ==========================================
// 繪製火車 (全域智慧連線版)
// ==========================================
// 車號 → 列車（同 timetable.find 取第一筆）。繪圖時每台有直通/併結的車都要查伴侶車，
// 逐筆 find 上萬班車（如 JR 東日本）縮小全覽時一幀要上千毫秒。timetable 只會整個換掉、
// 不會原地增刪，故以陣列本身判斷索引是否過期。
let _trainIndexSource = null;
let _trainIndex = new Map();
function findTrainByNo(id) {
    if (_trainIndexSource !== timetable) {
        _trainIndex = new Map();
        timetable.forEach(t => {
            const key = String(t.no || t.train_no || t.id);
            if (!_trainIndex.has(key)) _trainIndex.set(key, t);
        });
        _trainIndexSource = timetable;
    }
    return _trainIndex.get(String(id));
}

// 列車在 seg 上從第 i 站到第 j 站實際走的里程；查不到里程（他社區間等）回傳 Infinity
const segKmCache = new WeakMap();   // 拓樸 segment → Map(站 id → [里程, ...])
function runKm(topoSeg, seg, i, j) {
    if (!topoSeg || seg.is_other) return Infinity;
    let kms = segKmCache.get(topoSeg);
    if (!kms) {
        kms = new Map();
        topoSeg.stations.forEach(st => {
            const id = String(st.id);
            if (!kms.has(id)) kms.set(id, []);
            kms.get(id).push(st.km);
        });
        segKmCache.set(topoSeg, kms);
    }
    let total = 0;
    for (let k = i; k < j; k++) {
        const a = kms.get(String(seg.s[k])), b = kms.get(String(seg.s[k + 1]));
        if (!a || !b) return Infinity;
        let best = Infinity;
        for (const x of a) for (const y of b) best = Math.min(best, Math.abs(x - y));
        total += best;
    }
    return total;
}

// 列車從圖上的 a 站開出、經過一些圖上沒有的站後到 b 站：能不能直接連線？
// 兩站在圖上要相鄰（中間沒有被跳過的站），且實際里程與圖上相近（並行的路線，不是繞遠路回來）。
// 如 赤羽→川口→…→南浦和→浦和 的宇都宮線列車，在只有 赤羽–浦和 的高崎線視圖上。
function canBridge(a, b, km) {
    for (const [s1, i1, k1] of a.at) {
        for (const [s2, i2, k2] of b.at) {
            if (s1 === s2 && Math.abs(i1 - i2) === 1 && km <= Math.abs(k1 - k2) * 1.5 + 1) return true;
        }
    }
    return false;
}

function drawTrains() {
    const wrapper = document.getElementById('canvas-wrapper');
    const viewTop = camera.y - 200;
    const viewBottom = camera.y + canvas.clientHeight + 200;
    const viewLeft = camera.x - 200;
    const viewRight = camera.x + canvas.clientWidth + 200;

    let presetKey = currentRouteView; 
    let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";
    const { copyStart, copyEnd } = isCircular
        ? getCircularCopyRange(loopHeight, viewTop, viewBottom)
        : { copyStart: 0, copyEnd: 0 };

    let colorIndex = isDarkMode ? 0 : 1;
    let fallbackColor = isDarkMode ? "#FFFFFF" : "#000000";

    // view preset 的 strict_segments：只畫跑在本視圖 segment 上的段。預設（false）依站 id 畫，
    // 同站的他線列車也會出現；組合系統裡新幹線與在來線共用站時，用它讓在來線視圖不混入新幹線。
    const presetObj = settings?.view_presets?.[presetKey];
    const viewSegIds = new Set((presetObj?.lines || []).map(l => typeof l === 'string' ? l : l.id));
    const strictSegIds = presetObj?.strict_segments ? viewSegIds : null;

    // 切片有 train（選用，一個或多個車次）：縱軸照行駛順序排，同一路段會出現不只一次，這些車次只畫在自己的切片上
    // up：其中由下往上走的車次
    const ownSlices = new Map(), upward = new Set();
    (presetObj?.lines || []).forEach((l, i) => {
        for (const no of l.train ? [l.train].flat() : []) ownSlices.set(no, (ownSlices.get(no) || new Set()).add(i));
        for (const no of l.up || []) upward.add(no);
    });
    // 其他列車則每次出現都畫：切片分成幾組（組內沒有重複的區間），一組畫一遍
    const passes = [];
    if (ownSlices.size) presetObj.lines.forEach((l, i) => {
        const [lo, hi] = [Math.min(l.from, l.to), Math.max(l.from, l.to)];
        const now = passes[passes.length - 1];
        if (!now || l.gap || now.some(({ id, lo: a, hi: b }) => id === l.id && lo < b && hi > a)) passes.push([{ i, id: l.id, lo, hi }]);
        else now.push({ i, id: l.id, lo, hi });
    });

    const topoSegById = topology ? buildTopoSegIndex(topology) : new Map();   // 首頁階段還沒載入路線
    const drawnCoupledSegments = new Set();

    ctx.save();
    ctx.translate(-camera.x, -camera.y);

    ctx.beginPath();
    let startX = CONFIG.paddingLeft;
    let endX = timeToX(1560); // 26小時邊界
    // 上下範圍跟著鏡頭走：固定 ±50000 在高倍率放大時世界座標會超出範圍，線條被裁掉
    ctx.rect(startX, viewTop, endX - startX, viewBottom - viewTop);
    ctx.clip(); // 喀嚓！限制火車只在 0:00~26:00 內畫圖

    // 🌟 注意：這裡不要有任何 ctx.save() 或 ctx.translate()！
    // 直接緊接著宣告 drawSingleTrain
    const drawSingleTrain = (train, isVIP, isHovered, isPartner = false) => {
        const no = ownSlices.size && !train._isYesterday ? (train._nos || [String(train.no)]).find(no => ownSlices.has(no)) : undefined;
        if (no !== undefined || !passes.length) {
            const own = no === undefined ? null : { slices: ownSlices.get(no), up: upward.has(no) };
            drawOnce(train, isVIP, isHovered, isPartner, own, null, true);
        }
        else {
            train._hitPoints = [];
            passes.forEach(pass => {
                // 只碰到一站的不畫，否則會留下孤立的點與站名
                const on = new Set(train.segments.flatMap(seg => seg.s).filter(id => lookupY[id]?.some(o => pass.some(p => o.slices.includes(p.i)))));
                if (on.size > 1) drawOnce(train, isVIP, isHovered, isPartner, null, pass, false);
            });
        }
    };
    // own：這班車自己的切片；pass：這一遍只畫這幾個切片；fresh：清掉上次的麵包屑（分幾遍畫時要接著記）
    const drawOnce = (train, isVIP, isHovered, isPartner, own, pass, fresh) => {
        // ==========================================
        // 🌟 1. 先決定這台車「原本的」顏色和粗細
        // ==========================================
        let baseColor = fallbackColor;
        let baseWidth = train.w || 1.5; // 通用的保底粗細 (如果設定檔沒寫，預設 1.5)

        let _tc = getTrainColorValue(train.type);
        if (_tc) {
            let typeStyle = _tc;
            baseColor = typeStyle[colorIndex]; // 抓取顏色 (深色/淺色模式)
            
            // 🌟 終極通用解法：如果有設定第三個參數，就把它當作該車種的專屬粗細！
            if (typeStyle.length > 2) {
                baseWidth = typeStyle[2];
            }
        }

        let trainColor = baseColor;
        let lineWidth = baseWidth;

        // ==========================================
        // 🌟 2. 再根據狀態換衣服 (這時候 baseColor 已經準備好了)
        // ==========================================
        if (isVIP || isPartner) {
            trainColor = '#FFD700'; // 🌟 點擊的主角：亮黃色
            lineWidth = 4.0;
        } else if (isHovered) {
            let adjustAmount = isDarkMode ? 70 : -50; 
            // 這裡就不會再報 baseColor is not defined 囉！
            trainColor = adjustBrightness(baseColor, adjustAmount); 
            lineWidth = baseWidth; 
        }

        // 3. 把算好的顏色交給畫筆
        ctx.strokeStyle = trainColor; 
        ctx.lineWidth = lineWidth;

        // 4. 無條件清空麵包屑袋子
        // 🌟 優化 3：重複利用陣列，不重新要記憶體空間！
        if (!train._hitPoints) {
            train._hitPoints = [];
        }
        if (fresh) train._hitPoints.length = 0; // 這樣可以清空陣列，但不會產生垃圾！ 

        // 🚀 視口剔除：整車時間範圍完全在畫面左右之外時，直接跳過昂貴的座標運算與繪製。
        // （大型路線如 JR西日本 數千班車，縮放時可避免每幀為離畫面的車重算座標 → 大幅減卡頓）
        if (!isVIP && !isHovered && !isPartner && train.segments && train.segments.length) {
            let _segs = train.segments;
            let _lastSeg = _segs[_segs.length - 1];
            let _t0 = _segs[0].t[0];
            let _t1 = _lastSeg.t[_lastSeg.t.length - 1];
            if (_t0 != null && _t1 != null) {
                let _xa = timeToX(Math.min(_t0, _t1));
                let _xb = timeToX(Math.max(_t0, _t1));
                if (_xb < viewLeft || _xa > viewRight) return;
            }
        }

        let trainLastBaseY = null;
        let wrapOffset = 0;
        // 最近一個在圖上的站：{ opt, y, t 發車時刻, km 之後在圖外走的里程 }，跨路段保留
        let lastOn = null;
        
        // ... (下面接續你原本的座標計算跟撒麵包屑邏輯) ...

        // 👉 下面這整段是你原本超厲害的座標運算，完全沒變！
        train.segments.forEach((seg, segIdx) => {
            if (strictSegIds && !strictSegIds.has(seg.id)) { lastOn = null; return; }
            // 跨公司直通車：各家的車種名稱不同時，依該區間的車種上色
            if (seg._type && !isVIP && !isPartner) {
                const own = getTrainColorValue(seg._type);
                if (own) ctx.strokeStyle = isHovered ? adjustBrightness(own[colorIndex], isDarkMode ? 70 : -50) : own[colorIndex];
            }
            const topoSeg = topoSegById.get(String(seg.id));
            // separate_track 的段不在本視圖上：斷開，不可穿過它沒經過的站（藤城支線的車穿過新函館北斗）
            if (topoSeg?.separate_track && !viewSegIds.has(seg.id)) { lastOn = null; return; }
            let unwrappedCoords = [];
            // offView[i]：第 i 站不在圖上，但前後可以直接連線 → 不提筆
            let offView = [];
            let lastOnIdx = -1;     // 本路段內最近一個在圖上的站
            let leadIn = null;      // 由前一路段跨進來的起點（交會站不在圖上）
            // breakBefore[i]：第 i-1 站與第 i 站不在同一段、也不在相接的兩段上（如自訂路線首尾的東京、神田），不能直接連線
            let breakBefore = [];
            let prevOpt = null;
            for (let i = 0; i < seg.s.length; i++) {
                let st_id = seg.s[i];
                let options = lookupY[st_id];
                // 順著這班車排的圖：只會往同一個方向走，取自己的切片裡還沒走過的第一個位置
                if (own && options) {
                    const way = own.up ? -1 : 1;
                    options = options.filter(o => o.slices.some(s => own.slices.has(s)) && (trainLastBaseY === null || (o.y - trainLastBaseY) * way >= -1));
                    options = own.up ? options.slice(-1) : options.slice(0, 1);
                }
                if (pass && options) options = options.filter(o => pass.some(p => o.slices.includes(p.i)));
                if (!options || options.length === 0) { unwrappedCoords.push(null); breakBefore.push(false); prevOpt = null; continue; }

                let matchedOpt = options.find(opt => pass ? pass.some(p => p.id === seg.id && opt.slices.includes(p.i)) : opt.segId === seg.id);
                let chosen = options[0];
                if (matchedOpt) {
                    chosen = matchedOpt;
                } else if (trainLastBaseY !== null && options.length > 1) {
                    let minDist = Infinity;
                    options.forEach(opt => {
                        let dist = Math.abs(opt.y - trainLastBaseY);
                        if (dist < minDist) { minDist = dist; chosen = opt; }
                    });
                }
                let baseY = chosen.y;
                const gapStart = lastOnIdx >= 0 ? lastOnIdx : 0;
                const gap = lastOnIdx >= 0 ? i - lastOnIdx > 1 : lastOn !== null && (i > 0 || lastOn.off);
                if (gap && lastOn && canBridge(lastOn.opt, chosen, lastOn.km + runKm(topoSeg, seg, gapStart, i))) {
                    if (lastOnIdx >= 0) for (let k = lastOnIdx + 1; k < i; k++) offView[k] = true;
                    else leadIn = { y: lastOn.y, t: lastOn.t };
                }
                breakBefore.push(!!prevOpt && !prevOpt.slices.some(a => chosen.slices.some(b => a === b || sliceLinks.has(a + '|' + b))));
                prevOpt = chosen;

                if (trainLastBaseY !== null && isCircular) {
                    let dy = baseY - trainLastBaseY;
                    if (dy > loopHeight / 2) wrapOffset -= loopHeight; 
                    else if (dy < -loopHeight / 2) wrapOffset += loopHeight; 
                }
                
                unwrappedCoords.push(baseY + wrapOffset);
                trainLastBaseY = baseY;
                lastOnIdx = i;
                lastOn = { opt: chosen, y: baseY + wrapOffset, t: seg.t[i * 2 + 1], km: 0, off: false };
            }
            // 路段結尾在圖外：累計里程，留給下一路段判斷
            if (lastOn && lastOnIdx < seg.s.length - 1) {
                lastOn.km += runKm(topoSeg, seg, Math.max(lastOnIdx, 0), seg.s.length - 1);
                lastOn.off = true;
            }

            let minX = timeToX(seg.t[0]);
            let maxX = timeToX(seg.t[seg.t.length - 1]);

            for (let copy = copyStart; copy <= copyEnd; copy++) {
                let offsetY = isCircular ? ((copy * loopHeight) + CONFIG.paddingTop + loopHeight) : CONFIG.paddingTop;
                
                let minY = Infinity, maxY = -Infinity;
                for (let i = 0; i < unwrappedCoords.length; i++) {
                    if (unwrappedCoords[i] !== null) {
                        let y = unwrappedCoords[i] + offsetY;
                        if (y < minY) minY = y;
                        if (y > maxY) maxY = y;
                    }
                }

                if (maxX < viewLeft || minX > viewRight || maxY < viewTop || minY > viewBottom) continue; 
                
                ctx.save(); 
                // (我們已經在最外層設定了完美的左右裁切，這裡不需要再拿剪刀了，直接畫！)

                ctx.beginPath();
                let isDrawing = false;
                let leadDrawn = false;

                // ==========================================
                // 🌟🌟🌟 新增這行：只要畫布起了一個新的頭，麵包屑就強制斷開！避免產生隱形連線！
                // ==========================================
                train._hitPoints.push(null);

                // ==========================================
                // 【第一階段：畫主實線】(絕對忠於自己的時間，絕不互相等待)
                // ==========================================
                for (let i = 0; i < seg.s.length; i++) {
                    let y_raw = unwrappedCoords[i];
                    if (y_raw === null) { 
                        if (offView[i]) continue;
                        isDrawing = false; 
                        train._hitPoints.push(null); 
                        continue; 
                    }
                    if (leadIn && !leadDrawn) {
                        ctx.moveTo(timeToX(leadIn.t), leadIn.y + offsetY);
                        train._hitPoints.push({ x: timeToX(leadIn.t), y: leadIn.y + offsetY });
                        isDrawing = leadDrawn = true;
                    }
                    if (breakBefore[i] && isDrawing) {
                        ctx.stroke();
                        ctx.beginPath();
                        isDrawing = false;
                        train._hitPoints.push(null);
                    }

                    let y = y_raw + offsetY; 
                    let x_arr = timeToX(seg.t[i * 2]);
                    let x_dep = timeToX(seg.t[i * 2 + 1]);

                    // 把算好的真實座標存起來 (麵包屑)
                    train._hitPoints.push({ x: x_arr, y: y });
                    // 標成通過但有停留時間的（在不載客的地方折返，如四季島的東大宮）也要畫水平線，否則會變成斜的
                    const stays = seg.v[i] !== 2 || seg.t[i * 2 + 1] - seg.t[i * 2] >= 1;
                    if (stays) {
                        train._hitPoints.push({ x: x_dep, y: y });
                    }

                    if (!isDrawing) { 
                        if (i === 0 && segIdx > 0) {
                            ctx.moveTo(x_dep, y); // 新路段從自己的離站點出發！
                        } else {
                            ctx.moveTo(x_arr, y); 
                        }
                        isDrawing = true; 
                    } else { 
                        ctx.lineTo(x_arr, y); 
                    }

                    // 畫自己的停靠水平線
                    if (stays) {
                        ctx.lineTo(x_dep, y); 
                    }
                }
                ctx.stroke(); // 實線畫完，提筆！

                // ==========================================
                // 🌟🌟🌟 新增 A：精準疊加雙色虛線 (回歸物理真理版)
                // ==========================================
                if (train.coupled_with && !isVIP && !isPartner) {
                    let coupledInfos = train.coupled_with.filter(c => c.action === "split" || c.action === "merge");
                    
                    coupledInfos.forEach(cInfo => {
                        let partner = findTrainByNo(cInfo.train_id);

                        if (partner && partner.segments && partner.segments.length > 0) {
                            let pColor = fallbackColor;
                            let _ptc = getTrainColorValue(partner.type);
                            if (_ptc) pColor = _ptc[colorIndex];

                            // 交會站會在前後兩個 segment 各出現一次（如日根野同屬阪和線與関西空港線），去除相鄰重複
                            // 否則交會站本身會被誤判成「交會站之後仍與伴侶車共站」
                            const _stationOrder = (t) => {
                                let order = [];
                                t.segments.forEach(s => s.s.forEach(id => {
                                    id = String(id);
                                    if (order[order.length - 1] !== id) order.push(id);
                                }));
                                return order;
                            };
                            let myStations = _stationOrder(train);

                            let splitStation = String(cInfo.station_id);
                            let splitIdx = myStations.indexOf(splitStation);
                            
                            if (splitIdx !== -1) {
                                // 共用區間方向不能只看 action（伴侶車可能只列出獨走段，或資料的 split/merge 標註有誤）
                                // 1. 兩車在交會站前/後的同一站「同時刻」停靠 → 那一側就是共用區間
                                //    （只看站名會誤判：併結前可能各自先後停靠同一站）
                                // 2. 否則看誰在交會站始發/終到：在此始發 → 共用區間在前；在此終到 → 共用區間在後
                                // 3. 仍無法判定才依 action 推定
                                let partnerStations = _stationOrder(partner);
                                const _stopTimes = (t) => {
                                    let m = new Map();
                                    t.segments.forEach(s => s.s.forEach((id, k) => {
                                        if (s.v[k] !== 2) m.set(String(id), [s.t[k * 2], s.t[k * 2 + 1]]);
                                    }));
                                    return m;
                                };
                                let myTimes = _stopTimes(train), partnerTimes = _stopTimes(partner);
                                const _together = (id) => {
                                    let a = myTimes.get(id), b = partnerTimes.get(id);
                                    return !!a && !!b && Math.abs(a[0] - b[0]) < 1 && Math.abs(a[1] - b[1]) < 1;
                                };
                                let sharesBefore = myStations.slice(0, splitIdx).some(_together);
                                let sharesAfter = myStations.slice(splitIdx + 1).some(_together);
                                let pIdxAtSplit = partnerStations.indexOf(splitStation);
                                let startsHere = (pIdxAtSplit === 0);
                                let endsHere = (pIdxAtSplit !== -1 && pIdxAtSplit === partnerStations.length - 1);
                                if (startsHere === endsHere) {
                                    // 伴侶車貫穿交會站 → 改看本車自己是否在此始發/終到
                                    startsHere = (splitIdx === 0);
                                    endsHere = (splitIdx === myStations.length - 1);
                                }
                                let coupledDirection;
                                if (sharesBefore !== sharesAfter) coupledDirection = sharesBefore ? 'before' : 'after';
                                else if (startsHere !== endsHere) coupledDirection = startsHere ? 'before' : 'after';
                                else coupledDirection = (cInfo.action === 'split') ? 'before' : 'after';

                                ctx.save();
                                ctx.beginPath();
                                let isDrawingDash = false;

                                for (let i = 0; i < seg.s.length; i++) {
                                    let stId = String(seg.s[i]);
                                    let y_raw = unwrappedCoords[i];
                                    
                                    if (y_raw === null) { 
                                        if (offView[i]) continue;
                                        isDrawingDash = false; 
                                        continue; 
                                    }
                                    if (breakBefore[i]) isDrawingDash = false;
                                    
                                    let y = y_raw + offsetY;
                                    let myArr = seg.t[i * 2];
                                    let myDep = seg.t[i * 2 + 1];
                                    let x_arr = timeToX(myArr);
                                    let x_dep = timeToX(myDep);

                                    let currentIdx = myStations.indexOf(stId);
                                    let isCoupledRegion = false;

                                    if (coupledDirection === 'before') {
                                        isCoupledRegion = (currentIdx <= splitIdx);
                                    } else if (coupledDirection === 'after') {
                                        isCoupledRegion = (currentIdx >= splitIdx);
                                    }

                                    if (isCoupledRegion) {
                                        // --- 畫虛線的「到站」段 ---
                                        if (myArr !== null) {
                                            if (coupledDirection === 'after' && stId === splitStation) {
                                                isDrawingDash = false; 
                                            } else {
                                                if (!isDrawingDash) {
                                                    ctx.moveTo(x_arr, y);
                                                    isDrawingDash = true;
                                                } else {
                                                    ctx.lineTo(x_arr, y);
                                                }
                                            }
                                        }
                                        
                                        // --- 畫虛線的「停靠」段 ---
                                        if (seg.v[i] !== 2 && myDep !== null) {
                                            if (coupledDirection === 'before' && stId === splitStation) {
                                                // 🌟 分岔站特判：虛線只能畫到「第一台車離開」的瞬間！
                                                let pDep = myDep; 
                                                if (partner.segments) {
                                                    let pSeg = partner.segments.find(s => s.s.map(String).includes(stId));
                                                    if (pSeg) {
                                                        let pIdx = pSeg.s.findIndex(sid => String(sid) === stId);
                                                        pDep = pSeg.t[pIdx * 2 + 1];
                                                    }
                                                }
                                                // 誰先發車就取誰的時間 (Math.min)
                                                let splitTime = Math.min(myDep, pDep !== undefined && pDep !== null ? pDep : myDep);
                                                let x_split = timeToX(splitTime);

                                                if (!isDrawingDash) {
                                                    ctx.moveTo(x_split, y);
                                                    isDrawingDash = true;
                                                } else {
                                                    ctx.lineTo(x_split, y);
                                                }
                                                isDrawingDash = false; // 畫完共用等待時間後，正式切斷虛線！
                                            } else {
                                                if (!isDrawingDash) {
                                                    ctx.moveTo(x_dep, y);
                                                    isDrawingDash = true;
                                                } else {
                                                    ctx.lineTo(x_dep, y);
                                                }
                                            }
                                        }
                                    } else {
                                        isDrawingDash = false;
                                    }
                                }

                                ctx.strokeStyle = pColor;
                                ctx.lineWidth = lineWidth + 0.8; 
                                ctx.setLineDash([12, 12]);
                                ctx.stroke();
                                ctx.restore();
                            }
                        }
                    });
                }

                // ==========================================
                // 🌟🌟🌟 新增 B：畫出水平短虛線 (直通接駁特效)
                // ==========================================
                // 確保這是在火車的「最後一個路段」才檢查
                if (train.coupled_with && segIdx === train.segments.length - 1) {
                    let directInfo = train.coupled_with.find(c => c.action === "direct");
                    if (directInfo) {
                        let nextTrain = findTrainByNo(directInfo.train_id);
                        if (nextTrain && nextTrain.segments.length > 0) {
                            
                            // 抓這台車的「最後一站」跟下一台車的「第一站」
                            let lastI = seg.s.length - 1;
                            let currentLastStationId = seg.s[lastI];
                            let nextFirstStationId = nextTrain.segments[0].s[0];
                            
                            // 🌟 修正：不比對中文站名，直接比對拓樸的車站 ID (例如 THK18 === THK18)
                            if (currentLastStationId === nextFirstStationId) {
                                let endY_raw = unwrappedCoords[lastI];
                                let endY = endY_raw !== null ? endY_raw + offsetY : null;

                                let endT = seg.t[lastI * 2 + 1];
                                if (endT === "" || endT === undefined) endT = seg.t[lastI * 2];
                                let endX = timeToX(endT);

                                let nextSeg = nextTrain.segments[0];
                                let startT = nextSeg.t[0];
                                if (startT === "" || startT === undefined) startT = nextSeg.t[1];
                                let startX = timeToX(startT);

                                // 確保座標有效，且時間是向後走的，才畫出接駁虛線
                                if (!isNaN(endX) && !isNaN(startX) && startX >= endX && endY !== null) {
                                    ctx.save();
                                    ctx.beginPath();
                                    ctx.moveTo(endX, endY);
                                    ctx.lineTo(startX, endY);
                                    
                                    ctx.strokeStyle = trainColor; // 延續自己原本的顏色
                                    ctx.setLineDash([]); 
                                    ctx.lineWidth = lineWidth; 
                                    ctx.stroke();
                                    ctx.restore();
                                }
                            }
                        }
                    }
                }

                // ==========================================
                // 🌟🌟🌟 新增 C：併結匯合的水平等待線
                // 本車抵達匯合站(如紀州路快速→日根野 08:28)後，與後段(関空快速 08:33 出發)之間
                // 因兩車時間不同會留下空隙，補上一段水平線銜接，避免列車看起來斷開。
                // ==========================================
                if (train.coupled_with && segIdx === train.segments.length - 1) {
                    let mergeInfo = train.coupled_with.find(c => c.action === "merge");
                    if (mergeInfo) {
                        let partner = findTrainByNo(mergeInfo.train_id);
                        let lastI = seg.s.length - 1;
                        let junctionId = String(seg.s[lastI]);

                        // 交會站必須是本車終點站，且與 coupled_with 記錄的匯合站一致
                        if (partner && partner.segments && partner.segments.length > 0 &&
                            String(mergeInfo.station_id) === junctionId) {

                            // partner 在交會站的離站時間（取最後一次出現，即繼續向後行駛的那段）
                            let partnerDep = null;
                            partner.segments.forEach(ps => {
                                let pIdx = ps.s.findIndex(sid => String(sid) === junctionId);
                                if (pIdx !== -1) {
                                    let d = ps.t[pIdx * 2 + 1];
                                    let a = ps.t[pIdx * 2];
                                    partnerDep = (d !== undefined && d !== null && d !== "") ? d : a;
                                }
                            });

                            let myArr = seg.t[lastI * 2];
                            if (myArr === null || myArr === undefined || myArr === "") myArr = seg.t[lastI * 2 + 1];
                            let endY = unwrappedCoords[lastI] !== null ? unwrappedCoords[lastI] + offsetY : null;

                            if (endY !== null && partnerDep !== null && myArr !== null && myArr !== undefined && myArr !== "") {
                                let startX = timeToX(myArr);
                                let endX = timeToX(partnerDep);
                                if (!isNaN(startX) && !isNaN(endX) && endX >= startX) {
                                    ctx.save();
                                    ctx.beginPath();
                                    ctx.moveTo(startX, endY);
                                    ctx.lineTo(endX, endY);
                                    ctx.strokeStyle = trainColor; // 延續自己原本的顏色
                                    ctx.setLineDash([]);
                                    ctx.lineWidth = lineWidth;
                                    ctx.stroke();
                                    ctx.restore();
                                }
                            }
                        }
                    }
                }

                // 🌟 3. 放下剪刀！讀取剛剛的存檔 (畫布恢復成無限大)
                ctx.restore();

                // ==========================================
                // 畫 VIP 車次的專屬字體
                if (isVIP || isPartner) {
                    ctx.save(); 

                    for (let i = 0; i < seg.s.length; i++) {
                        let y_raw = unwrappedCoords[i];
                        if (y_raw === null) continue; // 遇到斷點跳過

                        if (seg.v[i] === 2) continue; // 通過站不印字
                        
                        let y = y_raw + offsetY;
                        let arrT = seg.t[i * 2];
                        let depT = seg.t[i * 2 + 1];
                        let x_dep = timeToX(depT); // 出站的 X 座標
                        let x_arr = timeToX(arrT); // 抵達的 X 座標

                        // 🌟 1. 定義畫布的絕對邊界 (0:00 ~ 26:00)
                        let leftBoundary = CONFIG.paddingLeft;
                        let rightBoundary = CONFIG.paddingLeft + (1560 * CONFIG.scaleX);

                        // 🌟 2. 邊界過濾：如果抵達時間在右邊界之外，或是發車時間在左邊界之外，就直接隱形！
                        if (x_arr > rightBoundary || x_dep < leftBoundary) {
                            continue; 
                        }

                        // --- 3. 準備文字：站名與時間 ---
                        let stationName = getStationName(seg.s[i]);

                        // 🌟 1. 基礎直通時間修補
                        // ==========================================
                        // 🌟 修正：畫布文字也必須加入終點站與起點站的嚴格驗證
                        // ==========================================
                        let trLastSeg = train.segments[train.segments.length - 1];
                        let trLastSt = String(trLastSeg.s[trLastSeg.s.length - 1]);
                        let trFirstSt = String(train.segments[0].s[0]);

                        let isDirectOut = (segIdx === train.segments.length - 1 && i === seg.s.length - 1 &&
                            train.coupled_with && train.coupled_with.some(c => c.action === "direct" && String(c.station_id) === trLastSt &&
                                timetable.some(t => String(t.no || t.train_no || t.id) === String(c.train_id))));

                        let isDirectIn = (segIdx === 0 && i === 0 &&
                            train.coupled_with && train.coupled_with.some(c => c.action === "direct" && String(c.station_id) === trFirstSt &&
                                timetable.some(t => String(t.no || t.train_no || t.id) === String(c.train_id))));

                        // 環狀列車（trFirstSt === trLastSt）的起點/終點不套用直通時間覆寫
                        const isCircularTrain = (trFirstSt === trLastSt);

                        // 輔助函式：判斷某班車是否為環狀
                        const _checkPartnerCircular = (partnerTrain) => {
                            if (!partnerTrain || !partnerTrain.segments || partnerTrain.segments.length === 0) return false;
                            const pFirst = String(partnerTrain.segments[0].s[0]);
                            const pLastSeg = partnerTrain.segments[partnerTrain.segments.length - 1];
                            return pFirst === String(pLastSeg.s[pLastSeg.s.length - 1]);
                        };

                        if (isDirectOut && !isCircularTrain) {
                            let dInfo = train.coupled_with.find(c => c.action === "direct" && String(c.station_id) === trLastSt);
                            let nxt = dInfo && findTrainByNo(dInfo.train_id);
                            // partner 是環狀代表只是「同一地點車次接續」，不覆寫時間
                            if (nxt && !_checkPartnerCircular(nxt) && nxt.segments[0]) {
                                let nt = nxt.segments[0].t;
                                depT = (nt[1] !== undefined && nt[1] !== null && nt[1] !== "") ? nt[1] : nt[0];
                                x_dep = timeToX(depT);
                            }
                        } else if (isDirectIn && !isCircularTrain) {
                            let dInfo = train.coupled_with.find(c => c.action === "direct" && String(c.station_id) === trFirstSt);
                            let prv = dInfo && findTrainByNo(dInfo.train_id);
                            if (prv && !_checkPartnerCircular(prv) && prv.segments[prv.segments.length - 1]) {
                                let pt = prv.segments[prv.segments.length - 1].t;
                                let lastK = prv.segments[prv.segments.length - 1].s.length - 1;
                                arrT = (pt[lastK * 2] !== undefined && pt[lastK * 2] !== null && pt[lastK * 2] !== "") ? pt[lastK * 2] : pt[lastK * 2 + 1];
                                x_arr = timeToX(arrT);
                            }
                        }

                        let finalArrStr = formatTimeDisplay(arrT);
                        let finalDepStr = formatTimeDisplay(depT);
                        let displayText = "";
                        
                        // 🌟🌟🌟 核心修復：把排版變數拉到「最外層宣告」，這樣後面的畫布才抓得到！
                        let familyAlign = 'left';
                        let familyDrawX = x_dep;
                        let familyFallbackX = x_arr;

                        // 同一家族（併結/直通）的另一班車在本站「到、發時刻都不同」＝當時還沒連在一起，各走各的
                        // （如併結前各自停靠同一站）→ 時刻不可合併。在本站併結/分割/直通銜接的不算。
                        const _hereId = String(seg.s[i]);
                        const _linkedHere = (t) => t.coupled_with && t.coupled_with.some(c => String(c.station_id) === _hereId);
                        const separateArrHere = (other) => {
                            if (!other || other === train || !other.segments || _linkedHere(train) || _linkedHere(other)) return null;
                            for (let os of other.segments) {
                                let oi = os.s.findIndex(id => String(id) === _hereId);
                                if (oi === -1) continue;
                                let oArr = os.t[oi * 2], oDep = os.t[oi * 2 + 1];
                                return (typeof oArr === 'number' && typeof oDep === 'number' &&
                                    oArr !== seg.t[i * 2] && oDep !== seg.t[i * 2 + 1] && os.v[oi] !== 2) ? oArr : null;
                            }
                            return null;
                        };

                        // ==========================================
                        // 🌟 2. 終極發言權判定機制
                        // ==========================================
                        let isDesignatedSpeaker = false;

                        if (isVIP) {
                            // 環狀列車（起站 == 終站）的末站：isDirectOut=true 但時間不覆寫，正常顯示
                            // 本身是環狀，或 partner 是環狀（只是車次接續），終點標籤照常顯示
                            const _nxtForCheck = isDirectOut && (() => {
                                let di = train.coupled_with && train.coupled_with.find(c => c.action === "direct" && String(c.station_id) === trLastSt);
                                return di && findTrainByNo(di.train_id);
                            })();
                            if (!isDirectOut || isCircularTrain || _checkPartnerCircular(_nxtForCheck)) isDesignatedSpeaker = true;
                        } else if (isPartner && typeof selectedTrain !== 'undefined' && selectedTrain) {
                            let vipPresentHere = selectedTrain.segments.some(s => s.s.map(String).includes(String(seg.s[i])));

                            if (!vipPresentHere) {
                                // 若這是伴侶車的直通終站，讓後繼直通車統一印標籤，避免重複
                                let isPartnerDirectOutHere = (
                                    segIdx === train.segments.length - 1 && i === seg.s.length - 1 &&
                                    train.coupled_with &&
                                    train.coupled_with.some(c => c.action === "direct" && String(c.station_id) === String(seg.s[i]))
                                );
                                if (!isPartnerDirectOutHere) isDesignatedSpeaker = true;
                            } else {
                                // VIP 也停同一站，但若時間差距 > 10 分鐘，代表是不同時刻的過站
                                // （如 4237 在 22:00 出發天王寺，4237M 在 22:41 過天王寺），應各自顯示標籤
                                let myTime = seg.t[i * 2];
                                let vipTimeAtStation = null;
                                const stIdStr = String(seg.s[i]);
                                for (let vs of selectedTrain.segments) {
                                    let idx = vs.s.findIndex(id => String(id) === stIdStr);
                                    if (idx !== -1) { vipTimeAtStation = vs.t[idx * 2]; break; }
                                }
                                if (separateArrHere(selectedTrain) !== null) {
                                    isDesignatedSpeaker = true;
                                } else if (typeof myTime === 'number' && typeof vipTimeAtStation === 'number'
                                    && Math.abs(myTime - vipTimeAtStation) > 10) {
                                    // 若這是伴侶車的直通終站，VIP 會以 isDirectIn 模式畫合併標籤，此處讓出發言權
                                    let isPartnerDirectOutHere = (
                                        segIdx === train.segments.length - 1 && i === seg.s.length - 1 &&
                                        train.coupled_with &&
                                        train.coupled_with.some(c => c.action === "direct" && String(c.station_id) === String(seg.s[i]))
                                    );
                                    if (!isPartnerDirectOutHere) isDesignatedSpeaker = true;
                                } else {
                                    let vipLastSeg = selectedTrain.segments[selectedTrain.segments.length - 1];
                                    let vipLastSt = vipLastSeg.s[vipLastSeg.s.length - 1];
                                    if (String(vipLastSt) === String(seg.s[i])) {
                                        let vipDirectsToMe = selectedTrain.coupled_with && selectedTrain.coupled_with.some(c =>
                                            c.action === "direct" && String(c.train_id) === String(train.no || train.train_no || train.id)
                                        );
                                        if (vipDirectsToMe) isDesignatedSpeaker = true;
                                    }
                                }
                            }
                        }

                        else if (!selectedTrain) {
                            // 🌟 核心修復 3：如果畫布上什麼都沒點，大家都有發言權！
                            isDesignatedSpeaker = true;
                        }

                        // ==========================================
                        // 🌟 3. 只有拿到麥克風的人，才能進行字串推論組合！
                        // ==========================================
                        if (isDesignatedSpeaker) {
                            let myFamily = [];
                            if (typeof vipTrain !== 'undefined' && vipTrain) myFamily.push(vipTrain);
                            if (typeof partnerTrains !== 'undefined') myFamily.push(...partnerTrains);

                            let splitTrainA = null;
                            let splitTrainB = null;

                            for (let ft of myFamily) {
                                if (ft.coupled_with) {
                                    let sInfo = ft.coupled_with.find(c => (c.action === "split" || c.action === "merge") && String(c.station_id) === String(seg.s[i]));
                                    if (sInfo) {
                                        splitTrainA = ft;
                                        splitTrainB = findTrainByNo(sInfo.train_id);
                                        break; 
                                    }
                                }
                            }

                            if (splitTrainA && splitTrainB) {
                                // 🌟 尋找終點站 (自動往後追蹤直通)
                                const getFinalDest = (tObj) => {
                                    let curr = tObj;
                                    let visited = new Set([String(curr.no || curr.train_no || curr.id)]);
                                    while(true) {
                                        let dInfo = curr.coupled_with ? curr.coupled_with.find(cx => cx.action === "direct") : null;
                                        if(dInfo) {
                                            let nxt = findTrainByNo(dInfo.train_id);
                                            if (nxt && !visited.has(String(nxt.no || nxt.train_no || nxt.id))) {
                                                visited.add(String(nxt.no || nxt.train_no || nxt.id)); curr = nxt;
                                            } else break;
                                        } else break;
                                    }
                                    let lSeg = curr.segments[curr.segments.length-1];
                                    return getStationName(lSeg.s[lSeg.s.length-1]);
                                };
                                
                                // 🌟 尋找起點站 (自動往回追蹤直通)
                                const getOrigin = (tObj) => {
                                    let curr = tObj;
                                    let visited = new Set([String(curr.no || curr.train_no || curr.id)]);
                                    while(true) {
                                        let isDIn = curr.coupled_with && curr.coupled_with.some(cx => cx.action === "direct" && String(curr.segments[0].s[0]) === String(cx.station_id));
                                        if (isDIn) {
                                            let dInfo = curr.coupled_with.find(cx => cx.action === "direct" && String(curr.segments[0].s[0]) === String(cx.station_id));
                                            let prev = findTrainByNo(dInfo.train_id);
                                            if (prev && !visited.has(String(prev.no || prev.train_no || prev.id))) {
                                                visited.add(String(prev.no || prev.train_no || prev.id));
                                                curr = prev;
                                            } else break;
                                        } else break;
                                    }
                                    return getStationName(curr.segments[0].s[0]);
                                };

                                // 🌟 智慧時間萃取器
                                const extInfo = (tObj) => {
                                let arr = null, dep = null;
                                
                                // 🌟 新增：找出該車次的絕對頭尾站
                                let objLastSeg = tObj.segments[tObj.segments.length - 1];
                                let objLastSt = String(objLastSeg.s[objLastSeg.s.length - 1]);
                                let objFirstSt = String(tObj.segments[0].s[0]);

                                for (let s of tObj.segments) {
                                    let idx = s.s.findIndex(id => String(id) === String(seg.s[i]));
                                    if (idx !== -1) {
                                        arr = (s.t[idx*2] !== undefined && s.t[idx*2] !== null && s.t[idx*2] !== "") ? s.t[idx*2] : null;
                                        dep = (s.t[idx*2+1] !== undefined && s.t[idx*2+1] !== null && s.t[idx*2+1] !== "") ? s.t[idx*2+1] : null;
                                        if(arr === null && dep !== null) arr = dep; 
                                        if(dep === null && arr !== null) dep = arr; 

                                        // ==========================================
                                        // 🌟 加入 objLastSt 驗證 (修復提前觸發 Bug)
                                        // 將 idx === s.s.length - 1 改為嚴格比對絕對站名！
                                        // ==========================================
                                        let isDOut = (String(seg.s[i]) === objLastSt && tObj.coupled_with && tObj.coupled_with.some(c => c.action === "direct" && String(c.station_id) === objLastSt));
                                        if (isDOut) {
                                            let dInfo = tObj.coupled_with.find(c => c.action === "direct" && String(c.station_id) === objLastSt);
                                            let nxt = findTrainByNo(dInfo.train_id);
                                            if (nxt && nxt.segments[0]) {
                                                let nt = nxt.segments[0].t;
                                                let nDep = (nt[1] !== undefined && nt[1] !== null && nt[1] !== "") ? nt[1] : nt[0];
                                                if (nDep !== null) dep = nDep;
                                            }
                                        }

                                        // ==========================================
                                        // 🌟 加入 objFirstSt 驗證 (修復提前觸發 Bug)
                                        // 將 idx === 0 改為嚴格比對絕對站名！
                                        // ==========================================
                                        let isDIn = (String(seg.s[i]) === objFirstSt && tObj.coupled_with && tObj.coupled_with.some(c => c.action === "direct" && String(c.station_id) === objFirstSt));
                                        if (isDIn) {
                                            let dInfo = tObj.coupled_with.find(c => c.action === "direct" && String(c.station_id) === objFirstSt);
                                            let prv = findTrainByNo(dInfo.train_id);
                                            if (prv && prv.segments[prv.segments.length-1]) {
                                                let pt = prv.segments[prv.segments.length-1].t;
                                                let lK = prv.segments[prv.segments.length-1].s.length - 1;
                                                let pArr = (pt[lK*2] !== undefined && pt[lK*2] !== null && pt[lK*2] !== "") ? pt[lK*2] : pt[lK*2+1];
                                                if (pArr !== null) arr = pArr;
                                            }
                                        }
                                        break;
                                    }
                                }
                                return { arr, dep, dest: getFinalDest(tObj), origin: getOrigin(tObj) };
                            };

                                let iA = extInfo(splitTrainA);
                                let iB = extInfo(splitTrainB);


                                // ==========================================
                                // 🌟 修復 1：避開 JavaScript「0 是 falsy」的陷阱
                                // ==========================================
                                let minArr = Math.min(iA.arr ?? Infinity, iB.arr ?? Infinity);
                                let maxDep = Math.max(iA.dep ?? -Infinity, iB.dep ?? -Infinity);

                                // ==========================================
                                // 🌟 終極判斷：實體端點與時間差雙重驗證引擎
                                // ==========================================
                                let isJoin = false;
                                
                                let stA = splitTrainA.segments.flatMap(s => s.s).map(String);
                                let stB = splitTrainB.segments.flatMap(s => s.s).map(String);
                                let currentStId = String(seg.s[i]);
                                let idxA = stA.indexOf(currentStId);
                                let idxB = stB.indexOf(currentStId);

                                const hasDirect = (tObj) => tObj.coupled_with && tObj.coupled_with.some(c => c.action === "direct");

                                let isRealEndA = (idxA === stA.length - 1) && !hasDirect(splitTrainA);
                                let isRealEndB = (idxB === stB.length - 1) && !hasDirect(splitTrainB);
                                let isRealStartA = (idxA === 0) && !hasDirect(splitTrainA);
                                let isRealStartB = (idxB === 0) && !hasDirect(splitTrainB);

                                if (isRealEndA || isRealEndB) {
                                    isJoin = true;  
                                } else if (isRealStartA || isRealStartB) {
                                    isJoin = false; 
                                } else {
                                    isJoin = (iA.arr !== iB.arr); 
                                }

                                if (isJoin) {
                                    // 🚄 【匯合模式 JOIN】 
                                    let joins = [
                                        { t: iA.arr, str: `${formatTimeDisplay(iA.arr)}(${iA.origin})` },
                                        { t: iB.arr, str: `${formatTimeDisplay(iB.arr)}(${iB.origin})` }
                                    ].sort((a,b) => (a.t || 0) - (b.t || 0));
                                    
                                    let sharedDep = maxDep !== -Infinity ? maxDep : (iA.dep || iB.dep);
                                    displayText = `${joins[0].str}/${joins[1].str}-${formatTimeDisplay(sharedDep)} ${stationName}`;

                                    // 🌟 修復 2：解決「跑到很右邊」的問題！
                                    // 最佳視覺解法：改回 right-align，但「錨點設在 maxDep (離開時間)」！
                                    // 這樣文字會從離開時間「往回寫」，剛好蓋在兩台車匯合的 V 型空間上方。
                                    familyAlign = 'right'; 
                                    if (maxDep !== -Infinity) familyDrawX = timeToX(maxDep);
                                    if (minArr !== Infinity) familyFallbackX = timeToX(minArr);
                                    
                                    // 🌟 更新外圍已經宣告好的變數 (直接覆寫值，不要加 let！)
                                    // JOIN：left-align 從出發時間往右延伸，與 SPLIT 對稱
                                    // （right-align 會因標籤過長而延伸到抵達時間之前，位置偏左）
                                    familyAlign = 'left';
                                    if (maxDep !== -Infinity) familyDrawX = timeToX(maxDep);
                                    if (minArr !== Infinity) familyFallbackX = timeToX(minArr);

                                } else {
                                    // 🚄 【分離模式 SPLIT】
                                    let sharedArr = minArr !== Infinity ? minArr : null;
                                    let splits = [
                                        { t: iA.dep, str: `${formatTimeDisplay(iA.dep)}(${iA.dest})` },
                                        { t: iB.dep, str: `${formatTimeDisplay(iB.dep)}(${iB.dest})` }
                                    ].sort((a,b) => (a.t || 0) - (b.t || 0));
                                    
                                    displayText = `${formatTimeDisplay(sharedArr)}-${splits[0].str}/${splits[1].str} ${stationName}`;
                                    
                                    // 🌟 更新外圍已經宣告好的變數 (直接覆寫值，不要加 let！)
                                    familyAlign = 'left'; 
                                    if (maxDep !== -Infinity) familyDrawX = timeToX(maxDep);
                                    if (minArr !== Infinity) familyFallbackX = timeToX(minArr);
                                }
                            } else {
                                // 聚合時刻：取 myFamily 所有成員在此站最早到達、最晚出發
                                // 只合併時間接近（≤10分）的成員，避免把不同批次的天王寺停靠混在一起
                                let clusterArr = arrT;
                                let clusterDep = depT;
                                const refTime = (typeof arrT === 'number' ? arrT : depT) ?? 0;
                                const _stId = String(seg.s[i]);
                                const _trainId = String(train.no || train.train_no || train.id);
                                for (let ft of myFamily) {
                                    if (ft === train || !ft.segments) continue;
                                    const _sepArr = separateArrHere(ft);
                                    if (_sepArr !== null) {
                                        // 前後腳到站：先到的標在線的左側，避免與後到的標籤重疊
                                        if (_sepArr > arrT && _sepArr - arrT <= 10) {
                                            familyAlign = 'right';
                                            familyDrawX = x_arr;
                                            familyFallbackX = x_dep;
                                        }
                                        continue;
                                    }
                                    const _ftId = String(ft.no || ft.train_no || ft.id);
                                    // 直通串聯的成員不受 10 分鐘門檻限制（如 4631H→395M 在和歌山銜接）
                                    let isDirectChainHere = (
                                        (train.coupled_with && train.coupled_with.some(c =>
                                            c.action === "direct" && String(c.station_id) === _stId && String(c.train_id) === _ftId)) ||
                                        (ft.coupled_with && ft.coupled_with.some(c =>
                                            c.action === "direct" && String(c.station_id) === _stId && String(c.train_id) === _trainId))
                                    );
                                    for (let fSeg of ft.segments) {
                                        let fi = fSeg.s.findIndex(s => String(s) === _stId);
                                        if (fi < 0) continue;
                                        let fArr = fSeg.t[fi * 2];
                                        let fDep = fSeg.t[fi * 2 + 1];
                                        // 時間接近才納入聚合（拒絕同站不同批次），但直通串聯不受此限
                                        let fRef = typeof fArr === 'number' ? fArr : (typeof fDep === 'number' ? fDep : null);
                                        if (fRef === null || (!isDirectChainHere && Math.abs(fRef - refTime) > 10)) break;
                                        if (typeof fArr === 'number' && (clusterArr === null || fArr < clusterArr)) clusterArr = fArr;
                                        if (typeof fDep === 'number' && (clusterDep === null || fDep > clusterDep)) clusterDep = fDep;
                                        break;
                                    }
                                }
                                let cArr = formatTimeDisplay(clusterArr);
                                let cDep = formatTimeDisplay(clusterDep);
                                if (cArr === cDep) displayText = `${cArr} ${stationName}`;
                                else displayText = `${cArr}-${cDep} ${stationName}`;
                            }
                        } else {
                            displayText = ""; 
                        }

                        // ==========================================
                        // 🌟 4. 全域記憶體防護網 
                        // ==========================================
                        if (displayText !== "") {
                            // copy 編號納入 key：環狀圖每個複製版各自獨立，不互相抑制
                            // 原始時間納入 key：跨夜殘影與今日車在同站同名但時間相差 1440（不同 x 位置不重疊），需各自印出
                            let _tKey = (seg.t[i * 2] !== "" && seg.t[i * 2] != null) ? seg.t[i * 2] : seg.t[i * 2 + 1];
                            // 位置納入 key：順著車排的圖，同一站可能出現兩次
                            let uniqueKey = `${passes.length ? Math.round(y) : ''}_${copy}_${seg.s[i]}_${_tKey}_${displayText}`;
                            if (printedStationTexts.has(uniqueKey)) {
                                displayText = ""; 
                            } else {
                                printedStationTexts.add(uniqueKey);
                            }
                        }
                        // --- 5. 畫出文字 (雙向智慧防撞牆版) ---
                        if (displayText !== "") {
                            ctx.font = '14px "GlowSans", "Segoe UI", sans-serif'; 
                            ctx.fillStyle = isDarkMode ? '#FFFFFF' : '#000000'; 
                            ctx.textBaseline = 'middle';
                            ctx.shadowColor = isDarkMode ? 'rgba(0,0,0,0.8)' : 'rgba(255,255,255,0.8)';
                            ctx.shadowBlur = 4;

                            let textWidth = ctx.measureText(displayText).width;

                            if (familyAlign === 'right') {
                                if (familyDrawX - 8 - textWidth < leftBoundary) {
                                    ctx.textAlign = 'left';
                                    ctx.fillText(displayText, familyFallbackX + 8, y); 
                                } else {
                                    ctx.textAlign = 'right';
                                    ctx.fillText(displayText, familyDrawX - 8, y);
                                }
                            } else {
                                if (familyDrawX + 8 + textWidth > rightBoundary) {
                                    ctx.textAlign = 'right';
                                    ctx.fillText(displayText, familyFallbackX - 8, y); 
                                } else {
                                    ctx.textAlign = 'left';
                                    ctx.fillText(displayText, familyDrawX + 8, y);
                                }
                            }
                        }
                    }

                    ctx.restore(); 
                }
            }
        });
    };
    // ==========================================
    // 結束打包
    // ==========================================


    // 🌟 真正的繪圖流程開始！(分四層畫)
    let vipTrain = null;
    let hoverTrainDraw = null;
    let partnerTrains = []; 

    // ==========================================
    // 🌟 效能大躍進：改用「快取機制」代替每幀重算！
    // 只有在「選中的火車/車站發生改變」時，才重新執行 BFS，否則直接讀取快取。
    // ==========================================
    
    // 判斷列車是否為環狀的輔助函式
    const _isCircularTrain = (t) => {
        if (!t.segments || t.segments.length === 0) return false;
        const fSt = String(t.segments[0].s[0]);
        const lSeg = t.segments[t.segments.length - 1];
        return fSt === String(lSeg.s[lSeg.s.length - 1]);
    };

    // 每次畫圖前，只要讀取剛剛存好的快取結果就好
    let partnerIds = selectedTrain ? cachedPartnerIds : new Set();
    let selectedNoStr = selectedTrain ? String(selectedTrain.no || selectedTrain.train_no || selectedTrain.id) : null;
    let stationChainSet = null;
    if (selectedStation && timetable) {
        if (!cachedStationChainSet || cachedStationChainSet._forStation !== selectedStation) {
            const s = new Set();
            s._forStation = selectedStation;
            for (const t of timetable) {
                const no = String(t.no || t.train_no || t.id);
                let hit = false;
                for (const seg of t.segments || []) {
                    if (hit) break;
                    for (let i = 0; i < seg.s.length; i++) {
                        if (String(seg.s[i]) === String(selectedStation) && seg.v[i] !== 2) {
                            s.add(no); hit = true; break;
                        }
                    }
                }
            }
            cachedStationChainSet = s;
        }
        stationChainSet = cachedStationChainSet;
    }

    // 每幀重置站名去重 Set，讓 VIP/Partner 的 drawSingleTrain 共享同一組記憶
    const printedStationTexts = new Set();

    // 第一次迴圈：畫普通車，把 VIP、Hover 和 Partner 扣留起來
    timetable.forEach(train => {
    // ... (下面接續你原本的 timetable.forEach 邏輯)
        
        if (!train._hitPoints) train._hitPoints = [];
        train._hitPoints.length = 0; 

        let trainNoStr = String(train.no || train.train_no || train.id || "");
        if (activeRouteFilterTrains !== null && !activeRouteFilterTrains.has(trainNoStr)) {
            return; 
        }

        if (!activeTrainTypes.has(train.type)) return; 
        
        // ==========================================
        // 🌟 找回遺失的車站過濾邏輯 (Focus Mode)
        // ==========================================
        if (stationChainSet && !stationChainSet.has(trainNoStr)) return;

        // 🌟 3. 狀態判斷與分發 (加入伴侶車攔截)
        if (train === selectedTrain) {
            vipTrain = train;
        } else if (selectedNoStr && trainNoStr === selectedNoStr) {
            // 跨夜殘影：與選取車同車號的另一份拷貝，一樣高亮（與選取家族其他成員時的行為一致）
            partnerTrains.push(train);
        } else if (partnerIds.has(trainNoStr)) {
            partnerTrains.push(train); // 攔截伴侶車！
        } else if (train === hoveredTrain) {
            hoverTrainDraw = train;
        } else {
            drawSingleTrain(train, false, false, false); 
        }
    });

    // 依序畫上層 (越後面畫的會壓在越上面)
    
    // 第二次：畫懸停的車
    if (hoverTrainDraw) drawSingleTrain(hoverTrainDraw, false, true, false); 
    
    // 🌟 第三次：畫伴侶車 (壓在普通車與懸停車的上方)
    partnerTrains.forEach(pTrain => drawSingleTrain(pTrain, false, false, true));

    // 第四次：畫點擊的主角 VIP 車 (永遠壓在最上面，也就是那條黃線)
    if (vipTrain) drawSingleTrain(vipTrain, true, false, false); 

    drawIdleRuns(presetObj?.lines || [], (no) => {
        const train = timetable.find(t => !t._isYesterday && (t._nos || [String(t.no)]).includes(no));
        return train && activeTrainTypes.has(train.type) && (!activeRouteFilterTrains || activeRouteFilterTrains.has(String(train.no)))
            && (!stationChainSet || stationChainSet.has(String(train.no))) ? train : null;
    });

    ctx.restore();
}

// 順著車排的圖（切片有 idle）：兩筆車次之間的回送沒有公布時刻，以虛線連起來
function drawIdleRuns(lines, trainOf) {
    for (let i = 0; i < lines.length; i++) {
        if (!lines[i].idle) continue;
        const first = i;
        while (lines[i + 1]?.idle) i++;
        const before = trainOf(lines[first - 1]?.train), after = trainOf(lines[i + 1]?.train);
        if (!before || !after) continue;
        const yOf = (slice, index) => {
            const st = topology.segments.find(s => s.id === lines[slice].id).stations[index];
            return lookupY[st.id].find(o => o.slices.includes(slice)).y + CONFIG.paddingTop;
        };
        const x1 = timeToX(before.segments[before.segments.length - 1].t.slice(-1)[0]), y1 = yOf(first, lines[first].from);
        const x2 = timeToX(after.segments[0].t[0]), y2 = yOf(i, lines[i].to);
        ctx.save();
        ctx.strokeStyle = ctx.fillStyle = getColor(getTrainColorValue(before.type));
        ctx.globalAlpha = 0.6;
        ctx.lineWidth = 1.5;
        ctx.setLineDash([6, 6]);
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
        const text = '時刻未公布';
        ctx.font = "13px 'GlowSans', sans-serif";
        if (Math.abs(x2 - x1) > ctx.measureText(text).width + 20) {
            ctx.globalAlpha = 0.9;
            ctx.textAlign = 'left';
            ctx.textBaseline = 'bottom';
            ctx.fillText(text, (x1 + x2) / 2 + 6, (y1 + y2) / 2 - 4);
        }
        ctx.restore();
    }
}

// ==========================================
// 🕒 繪製現在時間線 (跨夜影分身 + 智慧邊界版)
// ==========================================
function drawCurrentTimeLine() {
    const now = new Date();
    let currentMinutes = getCurrentSystemMinutes();

    // 🌟 抓取真實的螢幕高度，而不是被高畫質放大的 canvas.height
    const wrapper = document.getElementById('canvas-wrapper');
    const wrapperH = wrapper ? wrapper.clientHeight : canvas.height;
    const wrapperW = wrapper ? wrapper.clientWidth : canvas.width;

    const viewTop = camera.y;
    const viewBottom = camera.y + wrapperH; // 邊界對齊螢幕底部
    const viewLeft = camera.x;
    const viewRight = camera.x + wrapperW;

    // 🌟 拔除 _view 錯字！讓系統正確辨識環狀線，不再強制截斷紅線！
    let presetKey = currentRouteView; 
    let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";
    let routeStartY = CONFIG.paddingTop;
    let routeEndY = CONFIG.paddingTop + loopHeight;

    let lineTop = isCircular ? viewTop : Math.max(viewTop, routeStartY - 20);
    let lineBottom = isCircular ? viewBottom : Math.min(viewBottom, routeEndY + 20);

    ctx.save();
    ctx.translate(-camera.x, -camera.y);

    ctx.strokeStyle = "rgba(255, 80, 80, 0.9)";
    ctx.lineWidth = 2.0;
    ctx.setLineDash([6, 4]);
    ctx.fillStyle = "rgba(255, 80, 80, 0.9)";
    ctx.font = "bold 14px 'GlowSans', sans-serif";
    ctx.textAlign = "left";

    // 🌟 修正：只有當現在時間是凌晨 00:00 ~ 01:59 (即小於 120 分鐘) 時，才畫跨夜的影分身
    let timeCopies = [currentMinutes];
    if (currentMinutes < 120) {
        timeCopies.push(currentMinutes + 1440);
    }

    timeCopies.forEach(mins => {
        let x = timeToX(mins);

        if (x >= viewLeft && x <= viewRight) {
            ctx.beginPath();
            ctx.moveTo(x, lineTop);
            ctx.lineTo(x, lineBottom);
            ctx.stroke();

            // 讓紅線標籤也跟著智慧浮動，且保證不超出螢幕底部
            let labelY = isCircular 
                ? Math.max(viewTop + 60, CONFIG.paddingTop) 
                : Math.max(lineTop + 40, Math.min(viewBottom - 30, lineBottom - 20));
            
            let displayH = Math.floor(currentMinutes / 60);
            let displayM = currentMinutes % 60;
            ctx.fillText(displayH + ":" + displayM.toString().padStart(2, '0'), x + 8, labelY);
        }
    });

    ctx.restore();
}

// ==========================================
// 5. UI 構建與事件綁定 (完美底色版)
// ==========================================

// ==========================================
// 🌟 終極防跳動換線處理 (中央對焦雙軸記憶 + 智慧路線整理)
// ==========================================
// force：路網圖重選路徑時 preset key 不變（同一個自訂視角）但內容換了，仍要重新切換
function handleRouteSwitch(newRoute, force = false) {
    if (!force && currentRouteView === newRoute) return;

    // 取得畫布容器的真實尺寸，用來計算「螢幕正中央」
    const wrapper = document.getElementById('canvas-wrapper');
    const screenW = wrapper ? wrapper.clientWidth : canvas.width;
    const screenH = wrapper ? wrapper.clientHeight : canvas.height;

    // --- 1. 雙軸記憶：精準記下螢幕「正中央」的時間 (X) 和里程 (Y) ---
    let anchorDataX = 0;
    let anchorDataY = 0;
    if (loopKm > 0) {
        // 算出螢幕正中央的 X 座標
        let centerCamX = camera.x + (screenW / 2);
        anchorDataX = (centerCamX - CONFIG.paddingLeft) / CONFIG.scaleX; 
        
        // 算出螢幕正中央的 Y 座標 (加上降維運算)
        let centerCamY = camera.y + (screenH / 2);
        const currentLoopHeight = loopKm * CONFIG.scaleY;
        let relativeY = (centerCamY - CONFIG.paddingTop) % currentLoopHeight;
        if (relativeY < 0) relativeY += currentLoopHeight;
        anchorDataY = relativeY / CONFIG.scaleY; 
    }

    // --- 2. 切換狀態與 UI ---
    currentRouteView = newRoute;
    if (window.updateRouteButtons) window.updateRouteButtons();

    // --- 3. 背景偷偷計算新路線的總長度 (智慧整理器) ---
    let newLoopKm = 0;
    let selectedSegments = settings?.view_presets?.[newRoute]?.lines || [];
    let segmentsData = getProcessedSegments(selectedSegments, topology);
    
    segmentsData.forEach(data => {
        let stationsToDraw = data.stations;
        if (stationsToDraw.length > 0) {
            let startKm = stationsToDraw[0].km;
            let endKm = stationsToDraw[stationsToDraw.length - 1].km;
            newLoopKm += Math.abs(endKm - startKm) * data.scale + data.gap;
        }
    });
    
    loopKm = newLoopKm;
    

    autoFitScale();

    // --- 5. 座標補償：以「螢幕正中央」為基準，還原時間和里程 ---
    // 先算出目標時間和里程在新比例下的「絕對像素座標」
    let targetCenterX = CONFIG.paddingLeft + (anchorDataX * CONFIG.scaleX);
    let targetCenterY = CONFIG.paddingTop + (anchorDataY * CONFIG.scaleY);

    // 把鏡頭的左上角 (camera.x, camera.y) 減去螢幕一半，精準推回中央！
    camera.x = Math.round(targetCenterX - (screenW / 2));
    camera.y = Math.round(targetCenterY - (screenH / 2));

    // --- 6. 防禦性校正 (撞牆保護) ---
    if (loopKm > 0) loopHeight = loopKm * CONFIG.scaleY;
    checkInfiniteScroll();
    clampCamera();

    // --- 7. 安全重繪最終畫面 ---
    redrawAll();

    updateTrainTypeVisibility();
}

// 取得車種顏色陣列，相容舊格式（平鋪）和新格式（巢狀分組）
function getTrainColorValue(type) {
    if (!settings?.train_color) return null;
    const tc = settings.train_color;
    if (settings._trainColorGrouped) {
        for (const group of Object.values(tc)) {
            if (group[type]) return group[type];
        }
        return null;
    }
    return tc[type] || null;
}

// ---- 取得當下主題色碼的輔助函數 ----
function getColor(colorsArray) {
    if (!colorsArray) return isDarkMode ? "#555" : "#CCC";
    return isDarkMode ? colorsArray[0] : colorsArray[1];
}

// ---- 🌟 動態產生路線切換按鈕 (支援超過10條自動轉為下拉選單) ----
// 路網圖選線新增/更換自訂路徑後會再呼叫一次
function buildRouteSelector() {
    const routeContainer = document.getElementById('route-type-container');
    if (routeContainer) routeContainer.innerHTML = ''; 

    // 抓出 setting.json 裡面所有的視角 key
    const viewKeys = Object.keys(settings?.view_presets || {});

    // 如果視角只有 1 個(或沒有)，直接把整個切換區塊隱藏
    if (viewKeys.length <= 1) {
        if (routeContainer) routeContainer.style.display = 'none';
        let routeTitle = document.getElementById('route-title');
        if (routeTitle) routeTitle.style.display = 'none';
    } else {
        if (routeContainer) routeContainer.style.display = ''; 
        let routeTitle = document.getElementById('route-title');
        if (routeTitle) routeTitle.style.display = '';
    }
    
    // 核心防呆：如果目前記憶的視角「不在」新系統的視角清單中，強制洗掉重置
    if (viewKeys.length > 0 && !viewKeys.includes(currentRouteView)) {
        currentRouteView = viewKeys[0];
    }

    const dynamicRouteBtns = [];
    let routeSelectBox = null; // 🌟 紀錄下拉選單物件

    const updateRouteButtons = () => {
        let defaultBg = isDarkMode ? "#444444" : "#E0E0E0";
        let defaultBorder = isDarkMode ? "#555555" : "#CCCCCC";
        let defaultText = isDarkMode ? "#CCCCCC" : "#000000";
        let selectedText = isDarkMode ? "#000000" : "#FFFFFF";

        // 更新按鈕樣式 (如果當前是按鈕模式)
        dynamicRouteBtns.forEach(item => {
            let btn = item.btn;
            if (currentRouteView === item.key) {
                let routeColor = getColor(settings.view_presets[item.key].button_color);
                btn.style.backgroundColor = routeColor;
                btn.style.borderColor = routeColor;
                btn.style.color = selectedText;
            } else {
                btn.style.backgroundColor = defaultBg;
                btn.style.borderColor = defaultBorder;
                btn.style.color = defaultText;
            }
        });

        // 🌟 更新下拉選單的選中狀態與邊框顏色 (如果當前是選單模式)
        if (routeSelectBox) {
            routeSelectBox.value = currentRouteView;
            let routeColor = getColor(settings?.view_presets?.[currentRouteView]?.button_color);
            // 如果該路線有特殊設定顏色，就讓選單外框發光，否則套用預設邊框
            routeSelectBox.style.borderColor = routeColor !== (isDarkMode ? "#555" : "#CCC") ? routeColor : defaultBorder;
        }
    };

    // ==========================================
    // 🌟 核心判斷：超過 1 條用下拉選單，否則用按鈕
    // ==========================================
    if (viewKeys.length > 1) {
        if (routeContainer) routeContainer.className = 'select-group'; // 拔掉 flex 避免排版跑位
        
        routeSelectBox = document.createElement('select');
        routeSelectBox.className = 'route-select'; // 掛上專屬 CSS
        
        viewKeys.forEach(key => {
            const preset = settings.view_presets[key];
            const option = document.createElement('option');
            option.value = key;
            option.textContent = preset.name;
            routeSelectBox.appendChild(option);
        });

        // 當下拉選單改變時，觸發跳轉
        routeSelectBox.addEventListener('change', (e) => {
            handleRouteSwitch(e.target.value);
        });

        if (routeContainer) routeContainer.appendChild(routeSelectBox);

    } else {
        if (routeContainer) routeContainer.className = 'btn-group'; // 恢復按鈕排版
        
        viewKeys.forEach(key => {
            const preset = settings.view_presets[key];
            const btn = document.createElement('button');
            btn.className = 'pill-btn';
            btn.textContent = preset.name; 
            
            btn.addEventListener('click', () => handleRouteSwitch(key));
            
            if (routeContainer) routeContainer.appendChild(btn);
            dynamicRouteBtns.push({ key: key, btn: btn });
        });
    }

    window.updateRouteButtons = updateRouteButtons;
    updateRouteButtons();
}

function buildUI() {
    // ---- A. 路線切換 ----
    buildRouteSelector();

    // ---- B. 動態生成車種篩選按鈕 (通用萬用版，免寫 train_order) ----

    // 1. 抓出時刻表內實際有出現的車種集合
    // 注意：這裡刻意用全時刻表（不依 lookupY 過濾），確保切換路線視角時
    // 各視角專屬車種（如山陰只跑的まつかぜ）的 chip 一定存在於 DOM 中。
    // 顯示/隱藏邏輯由 updateTrainTypeVisibility() 負責。
    const dataTypes = new Set(timetable.map(t => t.type));
    
    let sortedTypes = [];
    
    // 2. 依照我們剛剛從純文字挖出來的 _rawOrder 來排序
    if (settings && settings._rawOrder && settings._rawOrder.length > 0) {
        settings._rawOrder.forEach(type => {
            if (dataTypes.has(type)) {
                sortedTypes.push(type);
            }
        });
    } else if (settings && settings.train_color) {
        // 保底機制：萬一正則表達式沒抓到，退回預設的 Object.keys
        Object.keys(settings.train_color).forEach(type => {
            if (dataTypes.has(type)) sortedTypes.push(type);
        });
    }

    // 3. 把資料有出現，但 setting.json 沒設定到的額外車種補在最後面
    dataTypes.forEach(type => {
        if (!sortedTypes.includes(type)) {
            sortedTypes.push(type);
        }
    });

    trainTypeContainer.innerHTML = '';
    
    // ==========================================
    // 🌟 新增：連動更新底部面板的專屬函數
    // ==========================================
    const syncBottomPanel = () => {
        if (selectedStation) {
            // 如果正在看車站面板，直接重新整理
            updateBottomPanelStation(selectedStation);
        } else if (selectedTrain) {
            // 如果正在看火車面板，但該車種被取消勾選了，就清空面板
            if (!activeTrainTypes.has(selectedTrain.type)) {
                selectedTrain = null;
                updateBottomPanel(null);
            }
        }
    };

    // 4. 建立個別車種按鈕的工廠函數（共用邏輯）
    const makeTypeBtn = (type) => {
        activeTrainTypes.add(type);
        const btn = document.createElement('button');
        btn.className = 'pill-btn';
        btn.textContent = type;
        const updateStyle = () => {
            let defaultBg = isDarkMode ? "#444444" : "#E0E0E0";
            let defaultBorder = isDarkMode ? "#555555" : "#CCCCCC";
            let defaultText = isDarkMode ? "#CCCCCC" : "#000000";
            let selectedText = isDarkMode ? "#000000" : "#FFFFFF";
            if (activeTrainTypes.has(type)) {
                let tColor = getColor(getTrainColorValue(type));
                btn.style.backgroundColor = tColor;
                btn.style.borderColor = tColor;
                btn.style.color = selectedText;
            } else {
                btn.style.backgroundColor = defaultBg;
                btn.style.borderColor = defaultBorder;
                btn.style.color = defaultText;
            }
        };
        updateStyle();
        btn._updateStyle = updateStyle;
        btn.addEventListener('click', () => {
            if (activeTrainTypes.has(type)) activeTrainTypes.delete(type);
            else activeTrainTypes.add(type);
            updateStyle();
            syncBottomPanel();
            redrawAll();
        });
        return btn;
    };

    // 5. 分組格式 vs 平鋪格式的渲染
    window._allGroupUpdateFns = []; // 提升到 window，主題切換時也能呼叫
    const allGroupUpdateFns = window._allGroupUpdateFns;
    if (settings._trainColorGrouped && settings.train_color) {
        // 巢狀分組：群組標題可折疊，點標題可全選/全取消該群組
        const groupBorderColor = isDarkMode ? "#444" : "#ddd";
        Object.entries(settings.train_color).forEach(([groupLabel, groupTypes]) => {
            const groupTypesInData = Object.keys(groupTypes).filter(t => sortedTypes.includes(t));
            if (groupTypesInData.length === 0) return;

            // 群組容器
            const groupDiv = document.createElement('div');
            groupDiv.className = 'train-type-group';
            groupDiv.style.cssText = `width:100%; margin-bottom:4px; border:1px solid ${groupBorderColor}; border-radius:8px; overflow:hidden;`;

            // 群組標題列
            const header = document.createElement('div');
            header.style.cssText = `display:flex; align-items:center; gap:6px; padding:4px 10px; cursor:pointer; user-select:none; font-size:12px; font-weight:bold; color:${isDarkMode?"#aaa":"#555"};`;
            const arrow = document.createElement('span');
            arrow.textContent = '▶';
            arrow.style.cssText = 'font-size:9px; transition:transform 0.2s;';
            const label = document.createElement('span');
            label.textContent = groupLabel;
            label.style.flex = '1';

            // 群組全選/全取消按鈕
            const groupToggleBtn = document.createElement('button');
            groupToggleBtn.style.cssText = `font-size:10px; padding:1px 6px; border-radius:4px; border:1px solid; cursor:pointer; font-weight:normal;`;
            const updateGroupToggle = () => {
                const allOn  = groupTypesInData.every(t => activeTrainTypes.has(t));
                const anyOn  = groupTypesInData.some(t => activeTrainTypes.has(t));
                const bg  = isDarkMode ? "#444" : "#e8e8e8";
                const bdr = isDarkMode ? "#666" : "#ccc";
                groupToggleBtn.textContent = allOn ? '全部不選' : '全選';
                groupToggleBtn.style.backgroundColor = allOn ? (isDarkMode?"#555":"#ddd") : bg;
                groupToggleBtn.style.borderColor = bdr;
                groupToggleBtn.style.color = isDarkMode ? "#ccc" : "#444";
                groupToggleBtn.style.opacity = anyOn || !allOn ? '1' : '0.6';
            };
            groupToggleBtn.addEventListener('click', (e) => {
                e.stopPropagation();
                const allOn = groupTypesInData.every(t => activeTrainTypes.has(t));
                if (allOn) groupTypesInData.forEach(t => activeTrainTypes.delete(t));
                else       groupTypesInData.forEach(t => activeTrainTypes.add(t));
                // 更新群組內個別按鈕樣式
                content.querySelectorAll('.pill-btn').forEach(b => { if (b._updateStyle) b._updateStyle(); });
                updateGroupToggle();
                syncBottomPanel();
                redrawAll();
            });
            updateGroupToggle();
            allGroupUpdateFns.push(updateGroupToggle);
            header.append(arrow, label, groupToggleBtn);

            // 群組內容（預設折疊）
            const content = document.createElement('div');
            content.style.cssText = `display:none; flex-wrap:wrap; gap:6px; padding:6px 8px;`;

            // 展開/折疊切換
            header.addEventListener('click', (e) => {
                if (e.target.closest('button')) return;
                const open = content.style.display === 'none';
                content.style.display = open ? 'flex' : 'none';
                arrow.style.transform = open ? 'rotate(90deg)' : '';
            });

            // 加入各車種按鈕（點個別按鈕後同步更新群組狀態）
            groupTypesInData.forEach(type => {
                const btn = makeTypeBtn(type);
                btn.addEventListener('click', () => updateGroupToggle());
                content.appendChild(btn);
            });
            groupDiv.append(header, content);
            trainTypeContainer.appendChild(groupDiv);
        });
        // 不在任何分組的車種補在最後（平鋪）
        const grouped = new Set(Object.values(settings.train_color).flatMap(g => Object.keys(g)));
        sortedTypes.filter(t => !grouped.has(t)).forEach(type => trainTypeContainer.appendChild(makeTypeBtn(type)));
    } else {
        // 舊格式：平鋪
        sortedTypes.forEach(type => trainTypeContainer.appendChild(makeTypeBtn(type)));
    }

    // ==========================================
    // 🌟 修正：將 addEventListener 改成 onclick
    // ==========================================
    // 全選
    btnAllTrains.onclick = () => {
        activeTrainTypes = new Set(sortedTypes);
        document.querySelectorAll('#train-type-container .pill-btn').forEach(b => { if(b._updateStyle) b._updateStyle(); });
        allGroupUpdateFns.forEach(fn => fn());
        syncBottomPanel();
        redrawAll();
    };

    // 全部不選
    btnNoTrains.onclick = () => {
        activeTrainTypes.clear();
        document.querySelectorAll('#train-type-container .pill-btn').forEach(b => { if(b._updateStyle) b._updateStyle(); });
        allGroupUpdateFns.forEach(fn => fn());
        syncBottomPanel();
        redrawAll();
    };
    
    // ==========================================
    // 🌟 側邊欄收合功能綁定 (修復幽靈連點 Bug)
    // ==========================================
    const sidebar = document.getElementById('sidebar');
    const toggleBtn = document.getElementById('sidebar-toggle');

    if (sidebar && toggleBtn) {
        // 🌟 核心修復：把 addEventListener 改成 onclick，保證這輩子永遠只有一個點擊事件！
        toggleBtn.onclick = () => {
            sidebar.classList.toggle('collapsed');
            
            // 切換箭頭方向
            toggleBtn.textContent = sidebar.classList.contains('collapsed') ? '‹' : '›';

            // 等待動畫跑完 (0.3秒)，重新測量並放大畫布
            setTimeout(() => {
                const wrapper = document.getElementById('canvas-wrapper');
                if (wrapper) {
                    // 🌟 這裡也確保換上我們的高畫質工具，防止側欄收合時畫質變糊！
                    initCanvas('diaCanvas', 'canvas-wrapper');
                    clampCamera();
                    redrawAll();
                }
            }, 300); 
        };
    }
}

// ==========================================
// 🌟 搜尋框文字同步助手
// ==========================================
window.updateSearchInputText = function(text) {
    const searchInput = document.getElementById('search-input');
    const clearBtn = document.getElementById('search-clear-btn');
    if (searchInput) {
        searchInput.value = text;
        // 同步顯示或隱藏右側的叉叉按鈕
        if (clearBtn) clearBtn.style.display = text.length > 0 ? 'block' : 'none';
    }
};

// ==========================================
// 🌟 歷史紀錄管理器 (LocalStorage)
// ==========================================
window.SearchHistoryManager = {
    key: 'tra_search_history',
    maxItems: 5, // 最多記憶 5 筆
    get() {
        try { return JSON.parse(localStorage.getItem(this.key)) || []; }
        catch (e) { return []; }
    },
    add(item) {
        let history = this.get();
        // 🌟 核心修正：改用 ID 判斷重複，避免日本私鐵多班「区間急行」互相覆蓋
        history = history.filter(h => (h.id ? h.id !== item.id : h.keyword !== item.keyword));
        history.unshift(item);
        if (history.length > this.maxItems) history.pop();
        localStorage.setItem(this.key, JSON.stringify(history));
    },
    clear() {
        localStorage.removeItem(this.key);
    },
    render() {
        let history = this.get();
        const searchResults = document.getElementById('search-results');
        if (!searchResults) return;

        if (history.length === 0) {
            searchResults.style.display = 'none';
            return;
        }

        let textColor = isDarkMode ? "#BBBBBB" : "#666666";
        let borderColor = isDarkMode ? "#444444" : "#DDDDDD";
        let clearColor = isDarkMode ? "#FF6666" : "#FF3333";

        let html = `<div style="padding: 8px 12px; font-size: 13px; color: ${textColor}; border-bottom: 1px solid ${borderColor}; display: flex; justify-content: space-between; align-items: center;">
                        <span>🕒 最近搜尋</span>
                        <span style="cursor: pointer; color: ${clearColor}; font-weight: bold;" onclick="clearSearchHistory(event)">清除</span>
                    </div>`;
        
        html += history.map((item, index) => {
            return `<div class="search-item selectable-item" style="display: flex; align-items: center;" onclick="triggerHistorySelect(${index})">
                        ${item.displayHtml}
                    </div>`;
        }).join('');
        
        searchResults.innerHTML = html;
        searchResults.style.display = 'block';
    }
};

// ==========================================
// 🌟 專屬火車歷史紀錄產生器 (支援隱藏設定與起訖時間)
// ==========================================
window.buildTrainHistoryData = function(train) {
    if (!train) return { id: "", keyword: "未知", displayHtml: "未知" };
    
    let rawNo = train.no || train.train_no || train.id || "未知";
    let trainNo = String(rawNo).split('|')[0];
    let tType = train.type || "";
    
    // 1. 讀取顯示設定
    let showType = !(settings && settings.show_train_type === false);
    let showId = !(settings && settings.show_train_id === false);
    
    let displayTitle = "";
    if (showType && showId) displayTitle = `${tType} ${trainNo}`;
    else if (showType && !showId) displayTitle = `${tType}`; // 如：区間急行
    else if (!showType && showId) displayTitle = `${trainNo}`; // 如：高鐵 0111
    else displayTitle = "列車";

    // 2. 抓取起終點與時間
    let startStationName = "未知";
    let endStationName = "未知";
    let startTime = "--:--";
    let endTime = "--:--";

    if (train.segments && train.segments.length > 0) {
        let firstSeg = train.segments[0];
        let lastSeg = train.segments[train.segments.length - 1];
        
        startStationName = getStationName(firstSeg.s[0]);
        endStationName = getStationName(lastSeg.s[lastSeg.s.length - 1]);
        
        let tStartRaw = firstSeg.t[0] !== null ? firstSeg.t[0] : firstSeg.t[1];
        let tEndRaw = lastSeg.t[lastSeg.t.length - 1] !== null ? lastSeg.t[lastSeg.t.length - 1] : lastSeg.t[lastSeg.t.length - 2];
        
        if (typeof formatTimeDisplay === 'function') {
            startTime = formatTimeDisplay(tStartRaw);
            endTime = formatTimeDisplay(tEndRaw);
        }
    }

    // 3. 組裝精美 UI
    let displayHtml = `
        <div style="display: flex; align-items: center; width: 100%;">
            <span class="search-item-badge badge-train">車次</span> 
            <span style="margin-left: 8px; margin-right: 8px; font-weight: bold;">${displayTitle}</span> 
            <span style="font-size: 13px; opacity: 0.8; margin-left: auto; display: flex; align-items: center; gap: 6px;">
                <span>${startStationName}</span>
                <span style="font-family: monospace;">${startTime}</span>
                <span style="color: #888;">➔</span>
                <span>${endStationName}</span>
                <span style="font-family: monospace;">${endTime}</span>
            </span>
        </div>`;
        
    return { id: trainNo, keyword: displayTitle, displayHtml: displayHtml };
};
// ==========================================

// 綁定給 HTML 呼叫的清除全域函數
window.clearSearchHistory = function(e) {
    e.stopPropagation();
    SearchHistoryManager.clear();
    document.getElementById('search-results').style.display = 'none';
};

// 綁定給 HTML 呼叫的歷史紀錄點擊函數
window.triggerHistorySelect = function(index) {
    let history = SearchHistoryManager.get();
    let item = history[index];
    if (!item) return;

    window.updateSearchInputText(item.keyword);
    
    if (item.type === 'station' || item.type === 'train') {
         // false 代表不要重複再存一次歷史紀錄
         window.triggerSearchSelect(item.type, item.id, null, false);
    } else if (item.type === 'route') {
         // 如果是區間車次，觸發 input 事件重新計算路線過濾
         const searchInput = document.getElementById('search-input');
         searchInput.dispatchEvent(new Event('input'));
         document.getElementById('search-results').style.display = 'none';
    }
};

// ==========================================
// 🌟 全域變數：用來記錄「路線過濾」模式下，目前符合的車次號碼
// ==========================================
let activeRouteFilterTrains = null; // null 代表沒有啟用路線過濾，Set() 代表有啟用

// ==========================================
// 🌟 搜尋功能整合 (修復跨系統閉包陷阱版)
// ==========================================
let isSearchBound = false;

function setupSearch() {
    const searchInput = document.getElementById('search-input');
    const searchResults = document.getElementById('search-results');
    const clearBtn = document.getElementById('search-clear-btn'); // 🌟 新增：抓取叉叉按鈕
    
    if (!searchInput || !searchResults) return;

    // 🌟 修正 1：移到綁定檢查之前
    // 確保每次切換系統時，提示文字都能正確更新
    let showId = !(settings && settings.show_train_id === false);
    // 範例路線：優先用 setting.search_example（環狀線等自動推導不出時可明確指定），
    // 否則從第一個 view preset 的起站~迄站自動取，再否則用拓樸首段首站~末段末站，
    // 避免寫死台鐵/私鐵站名套錯系統。
    let exampleRoute = (settings && settings.search_example) ? settings.search_example : "";
    if (!exampleRoute) {
        try {
            const segName = (id, which) => {
                let seg = topology.segments.find(s => s.id === id);
                if (!seg || !seg.stations.length) return null;
                return which === 'start' ? seg.stations[0].name : seg.stations[seg.stations.length - 1].name;
            };
            const endName = (lineEl, which) => {
                if (lineEl && typeof lineEl === 'object') {
                    if (which === 'start' && lineEl.start) return lineEl.start;
                    if (which === 'end' && lineEl.end) return lineEl.end;
                    return segName(lineEl.id, which);
                }
                return segName(lineEl, which);
            };
            let a = null, b = null;
            let preset = settings && settings.view_presets ? Object.values(settings.view_presets)[0] : null;
            let lines = preset && preset.lines ? preset.lines : null;
            if (lines && lines.length && topology && topology.segments) {
                a = endName(lines[0], 'start');
                b = endName(lines[lines.length - 1], 'end');
            }
            // preset 推不出（無 preset、或環狀首尾同站）→ 退用拓樸首段~末段
            if ((!a || !b || a === b) && topology && topology.segments && topology.segments.length) {
                a = segName(topology.segments[0].id, 'start');
                b = segName(topology.segments[topology.segments.length - 1].id, 'end');
            }
            if (a && b && a !== b) exampleRoute = `${a}~${b}`;
        } catch (e) {}
    }
    let exHint = exampleRoute ? ` (如: ${exampleRoute})` : "";
    searchInput.placeholder = (showId ? "車站、車次 或 路線找車" : "輸入車站 或 路線找車") + exHint;

    if (isSearchBound) return;
    isSearchBound = true;

    // ==========================================
    // 🌟 新增：綁定叉叉按鈕的點擊事件 (功能 100% 等同 ESC 鍵)
    // ==========================================
    if (clearBtn) {
        clearBtn.addEventListener('click', () => {
            let needsRedraw = false;

            // 1. 清空火車與車站的選取狀態，並重置底部面板
            if (selectedTrain || selectedStation) {
                selectedTrain = null;
                selectedStation = null;
                if (typeof updateBottomPanel === 'function') updateBottomPanel(null);
                needsRedraw = true;
            }

            // 2. 清空搜尋框、隱藏下拉選單、隱藏叉叉自己
            searchInput.value = '';
            searchResults.style.display = 'none';
            clearBtn.style.display = 'none'; 

            // 3. 解除路線過濾模式
            if (activeRouteFilterTrains !== null) {
                activeRouteFilterTrains = null;
                needsRedraw = true;
            }

            // 4. 重繪乾淨的畫布
            if (needsRedraw) {
                if (typeof requestRedraw === 'function') requestRedraw();
                else if (typeof redrawAll === 'function') redrawAll();
            }
        });
    }

    let currentFocus = -1; 

    document.addEventListener('click', (e) => {
        const themeBtn = document.getElementById('btn-theme');
        if (!searchInput.contains(e.target) && !searchResults.contains(e.target)
            && !(themeBtn && themeBtn.contains(e.target))) {
            searchResults.style.display = 'none';
        }
    });

    // 🌟 新增：點擊搜尋框時，如果是空的就顯示歷史紀錄
    searchInput.addEventListener('focus', () => {
        if (searchInput.value.trim().length === 0) {
            SearchHistoryManager.render();
        }
    });

    searchInput.addEventListener('input', (e) => {
        const rawText = e.target.value.trim().toLowerCase();

        // 🌟 新增：有打字就顯示叉叉，沒字就隱藏叉叉
        if (clearBtn) {
            clearBtn.style.display = rawText.length > 0 ? 'block' : 'none';
        }
        
        if (rawText.length === 0) {
            // 🌟 核心修改：如果是空的，不要隱藏，而是顯示歷史紀錄！
            SearchHistoryManager.render();
            if (activeRouteFilterTrains !== null) {
                activeRouteFilterTrains = null;
                if (typeof redrawAll === 'function') redrawAll(); 
            }
            return;
        }

        currentFocus = -1;
        const keywords = normalizeText(rawText).split(/[~\-\s,，、]+/).filter(k => k.length > 0);
        let searchData = [];
        let currentShowId = !(settings && settings.show_train_id === false);

        let previousFilterState = activeRouteFilterTrains;
        activeRouteFilterTrains = null; 

        // 🌟 修正 2：移至監聽器內部
        // 確保每次打字時，都是抓取當前系統最新的 topology (實體路線圖)
        let stationIdToNameMap = new Map();
        if (topology && topology.segments) {
            topology.segments.forEach(seg => {
                seg.stations.forEach(st => {
                    stationIdToNameMap.set(String(st.id), st.name);
                });
            });
        }

        // ==========================================
        // 模式 A：單關鍵字搜尋
        // ==========================================
        if (keywords.length === 1) {
            const keyword = keywords[0];
            let matchedStations = new Map(); 
            if (topology && topology.segments) {
                topology.segments.forEach(seg => {
                    seg.stations.forEach(st => {
                        let stName = st.name || "";
                        let stId = String(st.id || "");
                        let nameLower = normalizeText(stName);
                        let idLower = stId.toLowerCase();
                        let score = Math.max(
                            nameLower === keyword ? 3 : (nameLower.startsWith(keyword) ? 2 : (nameLower.includes(keyword) ? 1 : 0)),
                            idLower === keyword ? 3 : (idLower.startsWith(keyword) ? 2 : (idLower.includes(keyword) ? 1 : 0))
                        );
                        if (score > 0) {
                            if (!matchedStations.has(stName)) matchedStations.set(stName, { id: stId, name: stName, score: score });
                            else if (score > matchedStations.get(stName).score) matchedStations.get(stName).score = score; 
                        }
                    });
                });
            }
            matchedStations.forEach(data => searchData.push({ type: 'station', id: data.id, name: data.name, score: data.score }));

            if (currentShowId && timetable) {
                let matchedTrains = new Map(); 
                timetable.forEach(train => {
                    let trainNo = String(train.no || train.train_no || train.id || "");
                    let displayNo = trainNo.split('|')[0];
                    let displayNoLower = displayNo.toLowerCase();
                    let score = displayNoLower === keyword ? 3 : (displayNoLower.startsWith(keyword) ? 2 : (displayNoLower.includes(keyword) ? 1 : 0));
                    if (score > 0 && !matchedTrains.has(trainNo)) {
                        let startSta = "", endSta = "";
                        if (train.segments && train.segments.length > 0) {
                            let fSeg = train.segments[0];
                            let lSeg = train.segments[train.segments.length - 1];
                            if (fSeg.s && fSeg.s.length > 0) startSta = getStationName(String(fSeg.s[0]));
                            if (lSeg.s && lSeg.s.length > 0) endSta = getStationName(String(lSeg.s[lSeg.s.length - 1]));
                        }
                        matchedTrains.set(trainNo, { typeStr: train.type || "", no: trainNo, displayNo, score, startSta, endSta });
                    }
                });
                matchedTrains.forEach(data => searchData.push({ type: 'train', id: data.no, typeStr: data.typeStr, score: data.score, displayNo: data.displayNo, startSta: data.startSta, endSta: data.endSta }));
            }
        } 
        // ==========================================
        // 🌟 模式 B：多關鍵字路線搜尋 (BFS 跨車次拓樸尋路版)
        // 支援直通、拆解、併結的無縫搜尋！
        // ==========================================
        else if (keywords.length >= 2) {
            let startKeyword = keywords[0];
            let endKeyword = keywords[1];
            let filteredTrainNos = new Set(); 
            let uniqueSearchKeys = new Set();

            if (timetable) {
                // 1. 預先攤平所有車次的停靠站 (大幅提升 BFS 效能)
                let trainStopsCache = new Map();
                timetable.forEach(train => {
                    let stops = [];
                    if (train.segments) {
                        train.segments.forEach(seg => {
                            seg.s.forEach((stId, idx) => {
                                if (seg.v && seg.v[idx] === 2) return; // 跳過通過站
                                let nameStr = normalizeText(stationIdToNameMap.get(String(stId)) || "");
                                let idStr = String(stId).toLowerCase();

                                let isSingleTime = (seg.t.length === seg.s.length);
                                let arrTime = isSingleTime ? seg.t[idx] : seg.t[idx * 2];
                                let depTime = isSingleTime ? seg.t[idx] : seg.t[idx * 2 + 1];

                                let effDep = (depTime !== undefined && depTime !== null) ? depTime : arrTime;
                                let effArr = (arrTime !== undefined && arrTime !== null) ? arrTime : depTime;

                                stops.push({ stId: String(stId), nameStr, idStr, effArr, effDep });
                                
                                let tNo = String(train.no || train.train_no || train.id || "");
                            });
                        });
                    }
                    let cacheKey = String(train.no || train.train_no || train.id || "");
                    if (train._isYesterday) {
                        cacheKey += "_yest";
                    }
                    trainStopsCache.set(cacheKey, stops);
                });

                // 2. 開始全網掃描
                timetable.forEach(startTrain => {
                    let startTrainNo = String(startTrain.no || startTrain.train_no || startTrain.id || "");
    
                    // 🌟 讀取對應的專屬鑰匙
                    let cacheKey = startTrain._isYesterday ? startTrainNo + "_yest" : startTrainNo;
                    let stops = trainStopsCache.get(cacheKey);
                    
                    if (!stops) return;

                    // 找出這台車所有符合「起點」的車站
                    stops.forEach((startStop, sIdx) => {
                        if (startStop.idStr.includes(startKeyword) || startStop.nameStr.includes(startKeyword)) {
                            let startTime = startStop.effDep;
                            // 上車時間須落在今天：昨天跨夜殘影（時間已 -1440）在昨天就上車的那趟
                            // 是昨天的班次，否則會與今天的同號車重複（如 554 台北 21:47→花蓮 24:53）
                            if (startTime < 0) return;

                            // 🌟 啟動 BFS 廣度優先搜尋，跨越車次尋找終點！
                            let queue = [{
                                tObj: startTrain,
                                tNo: startTrainNo,
                                stops: stops,
                                currIdx: sIdx, // 從匹配到的起點開始往後找
                                pathNos: [startTrainNo],
                                sTime: startTime
                            }];

                            // 防護網：防止循環路線導致無窮迴圈
                            let visited = new Set([startTrainNo]);

                            while (queue.length > 0) {
                                let curr = queue.shift();
                                let foundEnd = false;

                                // A. 先在「目前的車次」往下找終點
                                for (let i = curr.currIdx; i < curr.stops.length; i++) {
                                    let stop = curr.stops[i];

                                    
                                    if (stop.idStr.includes(endKeyword) || stop.nameStr.includes(endKeyword)) {
                                        let endTime = stop.effArr;
                                        
                                        // 確保時間是合理的 (沒有時光倒流，也沒有抓到昨天的殘影)
                                        if (endTime > curr.sTime && endTime >= 0) { 
                                            // 🎉 找到了！將這條路徑上的「所有車次」都加入高亮名單！
                                            curr.pathNos.forEach(n => filteredTrainNos.add(n));
                                            
                                            // 視覺指紋防重複
                                            let visualKey = `${startTrainNo}_${curr.sTime}_${endTime}`;
                                            if (!uniqueSearchKeys.has(visualKey)) {
                                                uniqueSearchKeys.add(visualKey);
                                                
                                                // 如果起迄車號不同，UI 顯示箭頭 (例如 159B ➔ 159M)
                                                let dispId = startTrainNo;
                                                if (startTrainNo !== curr.tNo) dispId = `${startTrainNo} ➔ ${curr.tNo}`;

                                                searchData.push({
                                                    type: 'train',
                                                    id: startTrainNo, 
                                                    dispId: dispId,   // 新增專門用來顯示的 ID
                                                    typeStr: startTrain.type || "",
                                                    startTime: curr.sTime,
                                                    endTime: endTime,
                                                    score: 3
                                                });
                                            }
                                        }
                                        foundEnd = true;
                                        break; 
                                    }
                                }

                                if (foundEnd) continue; // 這條分支已經找到目標，不需再往下擴散

                                // B. 如果這台車跑完了還沒找到，跟著 coupled_with 跨越到下一台車！
                                if (curr.tObj.coupled_with) {
                                    curr.tObj.coupled_with.forEach(c => {
                                        let nTrainNo = String(c.train_id);
                                        if (!visited.has(nTrainNo)) {
                                            let nTrain = timetable.find(t => String(t.no || t.train_no || t.id) === nTrainNo);
                                            let nStops = trainStopsCache.get(nTrainNo);
                                            
                                            if (nTrain && nStops) {
                                                // 物理驗證：確保拆解/併結的車站，是在我們上車的車站「之後」！
                                                let isValid = false;
                                                if (c.action === "direct") {
                                                    isValid = true; // 直通代表全車延續，無條件合法
                                                } else if (c.station_id) {
                                                    let actIdx = curr.stops.findIndex(st => st.stId === String(c.station_id));
                                                    if (actIdx >= curr.currIdx) isValid = true; 
                                                } else {
                                                    isValid = true;
                                                }

                                                if (isValid) {
                                                    visited.add(nTrainNo);
                                                    queue.push({
                                                        tObj: nTrain,
                                                        tNo: nTrainNo,
                                                        stops: nStops,
                                                        currIdx: 0, // 切換到新車，從第 0 站開始掃描
                                                        pathNos: [...curr.pathNos, nTrainNo],
                                                        sTime: curr.sTime
                                                    });
                                                }
                                            }
                                        }
                                    });
                                }
                            }
                        }
                    });
                });
            }
            // 路線搜尋完成後，把已篩出車次的 direct 前段/後段也一起加入
            // （如 関空快速 4156M 過京橋後直通的 普通，從京橋出發故不在原路徑內）
            if (filteredTrainNos.size > 0 && timetable) {
                let extraNos = new Set();
                timetable.forEach(t => {
                    let tNo = String(t.no || t.train_no || t.id || "");
                    if (!filteredTrainNos.has(tNo)) return;
                    // Forward: direct successor
                    if (t.coupled_with) {
                        t.coupled_with.forEach(c => {
                            if (c.action === "direct") extraNos.add(String(c.train_id));
                        });
                    }
                    // Backward: direct predecessor
                    if (t.segments && t.segments.length > 0) {
                        let tFirstSt = String(t.segments[0].s[0]);
                        timetable.forEach(pt => {
                            if (!pt.coupled_with || !pt.segments || pt.segments.length === 0) return;
                            let ptLast = pt.segments[pt.segments.length - 1];
                            if (String(ptLast.s[ptLast.s.length - 1]) !== tFirstSt) return;
                            if (pt.coupled_with.some(c => c.action === "direct" && String(c.train_id) === tNo)) {
                                extraNos.add(String(pt.no || pt.train_no || pt.id || ""));
                            }
                        });
                    }
                });
                extraNos.forEach(n => filteredTrainNos.add(n));
            }

            if (filteredTrainNos.size === 0 && timetable) {
                // 路線搜尋無結果 → fallback：嘗試「每個關鍵字符合車種 OR 車號」
                // 例如「普通 1552」→ keywords=["普通","1552"] → 找 type="普通" AND no includes "1552"
                let seenFallbackNos = new Set();
                timetable.forEach(train => {
                    let typeLower = (train.type || "").toLowerCase();
                    let fullId = String(train.no || train.train_no || train.id || "");
                    let noDisplay = fullId.split("|")[0];
                    let noLower = noDisplay.toLowerCase();
                    if (keywords.every(k => typeLower.includes(k) || noLower.includes(k))) {
                        if (!seenFallbackNos.has(noDisplay)) {
                            seenFallbackNos.add(noDisplay);
                            searchData.push({ type: 'train', id: fullId, typeStr: train.type || "", score: 2 });
                        }
                    }
                });
                activeRouteFilterTrains = null; // fallback 不做路線過濾
            } else {
                activeRouteFilterTrains = filteredTrainNos;
            }
        }

        if (activeRouteFilterTrains !== previousFilterState) {
            if (typeof redrawAll === 'function') redrawAll();
        }

        // 1. 先取得使用者現在的本地時間 (轉換成當天分鐘數)
        const currentMinutes = getCurrentSystemMinutes();

        searchData.sort((a, b) => {
            // 優先比對分數
            if (b.score !== a.score) return b.score - a.score; 

            // 如果都有出發時間，進行「智能環狀時間排序」
            if (a.startTime !== undefined && b.startTime !== undefined) {
                
                // 🌟 核心魔法：如果這班車的發車時間「小於現在時間」，
                // 代表今天這班車已經開走了！我們將它偷偷 +1440，把它推到「明天」去排隊。
                // (如果它本來就已經是大於 1440 的跨夜車，就不受影響)
                let sortTimeA = a.startTime < currentMinutes ? a.startTime + 1440 : a.startTime;
                let sortTimeB = b.startTime < currentMinutes ? b.startTime + 1440 : b.startTime;

                return sortTimeA - sortTimeB;
            }

            // 保底機制：比對字串長度
            let aStr = a.type === 'station' ? a.name : a.id;
            let bStr = b.type === 'station' ? b.name : b.id;
            return aStr.length - bStr.length;
        });
        // --- 渲染結果 ---
        if (searchData.length > 0) {
            let resultsHtml = searchData.map(item => {
                if (item.type === 'station') {
                    return `<div class="search-item selectable-item" onclick="triggerSearchSelect('station', '${item.id}', this)"><span class="search-item-badge badge-station">車站</span> <span>${item.name}</span><span style="opacity: 0.5; font-size: 13px; margin-left: 8px; font-family: monospace;">(${String(item.id).split('/').pop()})</span></div>`;
                } else {
                    let routeBadge = keywords.length >= 2 ? `<span style="font-size: 12px; color: #FFA500; margin-left: 8px;">(直達)</span>` : "";
                    
                    // 🌟 核心升級：同時讀取 Type 和 ID 的顯示設定
                    let currentShowType = !(settings && settings.show_train_type === false);
                    let trainLabel = currentShowId ? "車次" : "列車";
                    
                    let displayParts = [];
                    if (currentShowType && item.typeStr) displayParts.push(item.typeStr);
                    if (currentShowId && item.id) {
                        let dispIdStr = item.displayNo || item.dispId || item.id;
                        dispIdStr = String(dispIdStr).replace(/\|[^ ]+/g, '');
                        displayParts.push(dispIdStr);
                    }
                    let trainDisplayText = displayParts.join(' ');
                    // 起訖站備註（有 display_no 代行班次、或多班同號時區分用）
                    let staAnnotation = (item.startSta || item.endSta)
                        ? `<span style="font-size:11px;opacity:0.5;margin-left:4px;">${item.startSta}→${item.endSta}</span>`
                        : "";
                    
                    let timeHtml = "";
                    if (item.startTime !== undefined && item.endTime !== undefined) {
                        let fStart = formatTimeDisplay(item.startTime);
                        let fEnd = formatTimeDisplay(item.endTime);
                        timeHtml = `<span style="font-size: 13px; opacity: 0.8; margin-left: auto; font-family: monospace;">${fStart} ➔ ${fEnd}</span>`;
                    }

                    return `<div class="search-item selectable-item" style="display: flex; align-items: center;" onclick="triggerSearchSelect('train', '${item.id}', this)">
                        <span class="search-item-badge badge-train">${trainLabel}</span>
                        <span style="margin-right: 4px;">${trainDisplayText}</span>${staAnnotation}
                        ${routeBadge}
                        ${timeHtml}
                    </div>`;
                }
            });
            searchResults.innerHTML = resultsHtml.join('');
        } else {
            let notFoundText = keywords.length >= 2 ? "找不到符合方向的直達車" : (currentShowId ? "找不到相符的車站或車次" : "找不到相符的車站");
            searchResults.innerHTML = `<div class="search-item" style="color: #888; justify-content: center; cursor: default;">${notFoundText}</div>`;
        }

        // 兩個關鍵字都是車站：最下方固定一列「含轉乘的方案」（沒有直達車時取代找不到的訊息）
        const transferPair = keywords.length >= 2 ? TransferUI.resolve(keywords[0], keywords[1]) : null;
        if (transferPair) {
            const row = document.createElement('div');
            row.className = 'search-item selectable-item search-item-transfer';
            row.textContent = searchData.length > 0 ? '🔁 查詢含轉乘的方案' : '🔁 沒有直達車，查詢轉乘方案';
            row.addEventListener('click', () => {
                searchResults.style.display = 'none';
                TransferUI.open(transferPair[0].id, transferPair[1].id);
            });
            if (searchData.length === 0) searchResults.replaceChildren();
            searchResults.appendChild(row);
        }

        searchResults.style.display = 'block';
    });

    // --- 攔截鍵盤事件 (上下鍵與智慧 Enter) ---
    searchInput.addEventListener('keydown', (e) => {
        let items = searchResults.querySelectorAll('.selectable-item');

        // 🌟 智慧 Enter 邏輯
        if (e.key === "Enter") {
            e.preventDefault(); // 防止表單預設送出

            let rawText = searchInput.value.trim();
            let keywords = normalizeText(rawText).split(/[~\-\s,，、]+/).filter(k => k.length > 0);

            // 判斷是否為區間搜尋（至少一個關鍵字符合拓樸站名）
            let isRouteSearch = false;
            if (keywords.length >= 2) {
                if (topology && topology.segments) {
                    isRouteSearch = keywords.some(k =>
                        topology.segments.some(seg =>
                            seg.stations.some(st => normalizeText(st.name || "").includes(k))
                        )
                    );
                } else {
                    isRouteSearch = /[~\-,，、]/.test(rawText);
                }
                if (isRouteSearch) {
                    SearchHistoryManager.add({
                        type: 'route',
                        id: rawText,
                        keyword: rawText,
                        displayHtml: `<span class="search-item-badge" style="background: #FFA500; color: #000;">區間</span> <span style="margin-left: 8px;">${rawText}</span>`
                    });
                }
            }

            // 狀況 A：選單是隱藏的 → 觸發新搜尋（不顯示可能過期的舊內容）
            if (searchResults.style.display === 'none') {
                searchInput.dispatchEvent(new InputEvent('input', { bubbles: true }));
                return;
            }
            // 狀況 B：選單已開著 → 執行選取動作
            else {
                if (currentFocus > -1) {
                    if (items[currentFocus]) items[currentFocus].click();
                }
                else if (items.length > 0 && !isRouteSearch) {
                    // 區間搜尋時不自動選第一班車，讓使用者用方向鍵選擇
                    items[0].click();
                }
            }
        } 
        // 🌟 上下鍵邏輯 (只有在選單開啟時才生效)
        else {
            if (searchResults.style.display === 'none' || items.length === 0) return;

            if (e.key === "ArrowDown") {
                e.preventDefault(); 
                currentFocus++; 
                addActive(items);
            } else if (e.key === "ArrowUp") {
                e.preventDefault(); 
                currentFocus--; 
                addActive(items);
            }
        }
    });

    function addActive(items) {
        if (!items) return false;
        removeActive(items);
        if (currentFocus >= items.length) currentFocus = 0;
        if (currentFocus < 0) currentFocus = (items.length - 1);
        items[currentFocus].classList.add("search-item-active");
        items[currentFocus].scrollIntoView({ block: 'nearest' });
    }
    function removeActive(items) { for (let i = 0; i < items.length; i++) items[i].classList.remove("search-item-active"); }
}

// ==========================================
// 🌟 供搜尋面板專用的全域觸發器 (支援歷史紀錄版)
// ==========================================
window.triggerSearchSelect = function(type, id, element, saveHistory = true) {
    const searchResults = document.getElementById('search-results');
    if (searchResults) searchResults.style.display = 'none';

    // 🌟 1. 存入歷史紀錄，並同步輸入框文字
    if (saveHistory) {
        let keyword = "";
        let displayHtml = "";
        
        if (type === 'station') {
            let stName = getStationName(id);
            keyword = stName;
            displayHtml = `<span class="search-item-badge badge-station">車站</span> <span style="margin-left: 8px;">${stName}</span>`;
        } else if (type === 'train') {
            let targetTrain = timetable.find(t => String(t.no || t.train_no || t.id) === String(id));
            if (targetTrain) {
                let historyData = window.buildTrainHistoryData(targetTrain);
                keyword = historyData.keyword;
                displayHtml = historyData.displayHtml;
            } else {
                keyword = id;
                displayHtml = `<span class="search-item-badge badge-train">車次</span> <span style="margin-left: 8px;">${id}</span>`;
            }
        }
        
        SearchHistoryManager.add({ type, id, keyword, displayHtml });
        window.updateSearchInputText(keyword);
    }

    // 2. 執行跳轉與選取
    if (type === 'station') {
        if (typeof window.triggerSelectStation === 'function') {
            window.triggerSelectStation(id);
        }
    } else if (type === 'train') {
        let targetTrain = timetable.find(t => String(t.no || t.train_no || t.id) === String(id));
        if (targetTrain && !activeTrainTypes.has(targetTrain.type)) {
            activeTrainTypes.add(targetTrain.type);
            document.querySelectorAll('#train-type-container .pill-btn').forEach(b => {
                if(b._updateStyle) b._updateStyle();
            });
        }
        if (typeof window.triggerSelectTrain === 'function') {
            window.triggerSelectTrain(id, false); // history already saved above
        }
    }
};

// ==========================================
// 🖱️ 底部面板：滑鼠滾輪與手機左右滑動切換 (無衝突整合版)
// ==========================================
function setupBottomBarScrolling() {
    const bottomBar = document.getElementById('bottom-bar');
    if (!bottomBar) return;

    // --- 1. 原本的滑鼠滾輪轉換邏輯 (維持不變) ---
    // 讓電腦版使用者可以用滾輪左右查看長長的車站列表
    bottomBar.addEventListener('wheel', (e) => {
        const scrollContainer = document.getElementById('bottom-scroll-container');
        if (scrollContainer) {
            e.preventDefault(); 
            e.stopPropagation(); 
            scrollContainer.scrollLeft += (e.deltaY * 1.5); 
        }
    }, { passive: false });

    // --- 2. 🌟 新增：手機端的手勢偵測 (Swipe Gesture) ---
    let touchStartX = 0;
    let touchStartY = 0;

    bottomBar.addEventListener('touchstart', (e) => {
        // 如果是雙指縮放，不介入
        if (e.touches.length > 1) return;
        touchStartX = e.touches[0].clientX;
        touchStartY = e.touches[0].clientY;
    }, { passive: true });

    bottomBar.addEventListener('touchend', (e) => {
        // 🛡️ 核心防護網 A：如果是在看「車站」，讓原生 CSS 去滑動，我們 JS 絕對不插手！
        if (selectedStation) return; 

        // 🛡️ 核心防護網 B：如果根本沒有選中火車，也不做事
        if (!selectedTrain) return;

        let touchEndX = e.changedTouches[0].clientX;
        let touchEndY = e.changedTouches[0].clientY;

        let deltaX = touchEndX - touchStartX;
        let deltaY = touchEndY - touchStartY;

        // 判斷是否為「明確的水平滑動」(水平位移 > 50px 且大於垂直位移)
        if (Math.abs(deltaX) > 50 && Math.abs(deltaX) > Math.abs(deltaY)) {
            
            // 抓出這台車所有的關聯車次 (直通 或 併結)
            let partners = selectedTrain.coupled_with ? selectedTrain.coupled_with.filter(c => c.action === 'split' || c.action === 'merge' || c.action === 'direct') : [];
            
            if (partners.length > 0) {
                // 如果只有一台伴侶車 (大部分新幹線的狀況)，不管左右滑都直接切過去
                if (partners.length === 1) {
                    window.switchTrainKeepView(partners[0].train_id);
                } 
                // 如果未來有「三車併結」等狀況，利用 deltaX 正負值決定方向
                else {
                    let targetIndex = deltaX < 0 ? 1 : 0; 
                    if (partners[targetIndex]) {
                        window.switchTrainKeepView(partners[targetIndex].train_id);
                    }
                }
            }
        }
    }, { passive: true });
}

// ==========================================
// 🌟 視窗與容器大小改變處理 (ResizeObserver 終極版)
// ==========================================
let resizeTimeout;
const canvasWrapperElement = document.getElementById('canvas-wrapper');

if (canvasWrapperElement) {
    // 建立一個變形監視器
    const resizeObserver = new ResizeObserver(entries => {
        clearTimeout(resizeTimeout);
        
        // 加上 150 毫秒的防抖，確保手機網址列縮放或排版完全穩定後才重繪
        resizeTimeout = setTimeout(() => {
            const rect = entries[0].contentRect;

            // 防呆：如果寬度或高度是 0 (例如切換頁面被隱藏)，不浪費效能
            if (rect.width === 0 || rect.height === 0) return;

            // 🌟 核心：在這裡抓取高畫質！這時候的物理像素絕對是 100% 完美的！
            initCanvas('diaCanvas', 'canvas-wrapper');

            // 🌟 resize 一律不重新 autoFitScale。
            // 開關底部面板/側欄、甚至手機網址列伸縮，都只是改變容器大小，不該重新適配比例：
            //   舊行為會把 scaleX 縮小 → 大型路線(JR西日本)整條時間軸縮到比螢幕窄
            //   → clampCamera 判定內容比螢幕窄 → 強制 camera.x 貼最左 → 運行圖跳到 0:00、且縮小。
            // （手機網址列會改變 window.innerHeight，所以「視窗有沒有變」無法可靠分辨面板開關，
            //   故乾脆完全不在 resize 重新 fit。初次載入 init 與切換路線 handleRouteSwitch 會各自做 fit。）
            // 保留使用者目前的 scaleX/scaleY 與鏡頭位置，只重新校正邊界並重繪。
            if (typeof clampCamera === 'function') clampCamera();
            if (typeof redrawAll === 'function') redrawAll();
        }, 150); 
    });

    // 啟動監視！死死盯著畫布的容器
    resizeObserver.observe(canvasWrapperElement);
}

// ==========================================
// 📱 手機版：拖曳調整側欄 / 底部面板高度
// ==========================================
// 點一下仍是原本的開關；上下拖曳則自由決定伸出多高，放開後記住該高度
// (寫入 CSS 變數 --sidebar-h / --bottom-bar-h，下次點開沿用)。拖到幾乎收起就直接收合。
// 開關狀態仍沿用原本的 .collapsed / .expanded class，其他程式碼不需更動。
(function initMobilePanelDrag() {
    const mobileQuery = window.matchMedia('(max-width: 768px)');
    const DRAG_THRESHOLD = 6;     // 位移超過這個像素才算拖曳，否則當成點擊
    const MIN_CANVAS = 60;        // 拖曳時至少保留給運行圖的高度
    let lastDragEnd = 0;

    // 拖曳結束後的那次 click 吃掉，避免又觸發原本的開關
    window.addEventListener('click', e => {
        if (Date.now() - lastDragEnd < 400) {
            e.stopPropagation();
            e.preventDefault();
        }
    }, true);

    // handleSelector: 可拖曳的元素 (用事件委派，面板內容重繪後仍有效)
    // sign: 手指往下移動時，高度增加 (+1) 還是減少 (-1)
    function bindDrag({ panel, handleSelector, sign, minH, maxH, isOpen, setOpen, cssVar }) {
        let drag = null;

        panel.addEventListener('pointerdown', e => {
            if (!mobileQuery.matches || !e.isPrimary) return;
            const handle = e.target.closest(handleSelector);
            if (!handle || !panel.contains(handle)) return;
            drag = {
                handle,
                pointerId: e.pointerId,
                startY: e.clientY,
                startH: isOpen() ? panel.getBoundingClientRect().height : minH(),
                prevVar: panel.style.getPropertyValue(cssVar),
                active: false,
            };
        });

        // move/up 掛在 window：拖曳剛開始還沒 capture 時手指可能已離開把手
        window.addEventListener('pointermove', e => {
            if (!drag || e.pointerId !== drag.pointerId) return;
            const dy = e.clientY - drag.startY;
            if (!drag.active) {
                if (Math.abs(dy) < DRAG_THRESHOLD) return;
                drag.active = true;
                // 確定是拖曳才抓 pointer，否則會吃掉標題內按鈕 (如併結車次) 的 click
                try { drag.handle.setPointerCapture(e.pointerId); } catch (_) {}
                panel.classList.add('is-resizing');
            }
            const h = Math.max(minH(), Math.min(maxH(), drag.startH + sign * dy));
            panel.style.setProperty(cssVar, `${Math.round(h)}px`);
            setOpen(true);
            drag.h = h;
        });

        const end = e => {
            if (!drag || e.pointerId !== drag.pointerId) return;
            const d = drag;
            drag = null;
            if (!d.active) return; // 純點擊，交給原本的 onclick
            lastDragEnd = Date.now();
            panel.classList.remove('is-resizing');
            if (d.h === undefined || d.h < minH() + 50) {
                // 拖到幾乎收起 → 收合，並保留上次的展開高度給下次點開用
                if (d.prevVar) panel.style.setProperty(cssVar, d.prevVar);
                else panel.style.removeProperty(cssVar);
                setOpen(false);
            }
        };
        window.addEventListener('pointerup', end);
        window.addEventListener('pointercancel', end);
    }

    const sidebar = document.getElementById('sidebar');
    const sidebarBtn = document.getElementById('sidebar-toggle');
    const bottomBar = document.getElementById('bottom-bar');
    const leftPanel = document.getElementById('left-panel');
    const appEl = document.getElementById('app');

    if (sidebar && sidebarBtn) {
        bindDrag({
            panel: sidebar,
            handleSelector: '#sidebar-toggle',
            sign: +1, // 側欄在上方，按鈕掛在底部：往下拉 = 變高
            minH: () => 0,
            maxH: () => appEl.clientHeight - bottomBar.getBoundingClientRect().height - MIN_CANVAS,
            isOpen: () => !sidebar.classList.contains('collapsed'),
            setOpen: open => {
                sidebar.classList.toggle('collapsed', !open);
                sidebarBtn.textContent = open ? '›' : '‹';
            },
            cssVar: '--sidebar-h',
        });
    }

    if (bottomBar && leftPanel) {
        const COLLAPSED_H = 110; // 與 style.css 手機版 #bottom-bar 收合高度一致
        bindDrag({
            panel: bottomBar,
            handleSelector: '.train-info-header',
            sign: -1, // 面板在下方：往上拉 = 變高
            minH: () => COLLAPSED_H,
            maxH: () => Math.max(COLLAPSED_H, leftPanel.clientHeight - MIN_CANVAS),
            isOpen: () => bottomBar.classList.contains('expanded'),
            setOpen: open => bottomBar.classList.toggle('expanded', open),
            cssVar: '--bottom-bar-h',
        });
    }
})();

// 保留 window.resize 僅作為極端狀況的備用
window.addEventListener('resize', () => {
    // 主要工作已經交給 ResizeObserver 了，這裡可以安心留空
});

// 統整重繪動作
function redrawAll() {
    clampCamera();
    
    camera.x = Math.round(camera.x);
    camera.y = Math.round(camera.y);

    // ==========================================
    // 🌟 終極防禦：不管前面狀態多混亂，強制把矩陣歸零、徹底洗淨實體畫布！
    // ==========================================
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(1, 0, 0, 1, 0, 0);               // 1. 矩陣歸零 (回到最原始物理座標)
    ctx.clearRect(0, 0, canvas.width, canvas.height); // 2. 怒清整個物理畫布，保證零殘影
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);           // 3. 重新開啟高畫質縮放
    
    // 1. 先畫最底層：網格線
    drawGrid(currentRouteView, 'lines'); 
    
    // 2. 中間層：畫火車線
    drawTrains();
    TransferUI.drawOverlay();   // 轉乘方案的搭乘區間與轉乘點
    
    // 3. 最上層：畫站名與時間標籤
    drawGrid(currentRouteView, 'labels');
    
    // 4. 現在時間的紅線
    drawCurrentTimeLine();      
    ViewHistory.note();         // 畫面狀態有變就記一步（上一頁／下一頁）
}

// ==========================================
// 綁定主題切換功能
// ==========================================
function bindThemeToggle() {

    // 🌟 1. 防呆鎖：如果已經綁定過了，就直接退堂，不要再綁第二次！
    if (isThemeBound) return; 
    
    // 🌟 2. 標記為已綁定
    isThemeBound = true;

    const btnTheme = document.getElementById('btn-theme');
    const btnThemeHome = document.getElementById('btn-theme-home');      // 首頁的，與側邊欄的同步
    btnThemeHome.addEventListener('click', () => btnTheme.click());

    // 🌟 新增：先抓到 HTML 裡面的 flatpickr CSS 標籤
    // (⚠️ 請確保你的 index.html 裡那行 CSS 有加上 id="flatpickr-theme")
    const flatpickrThemeLink = document.getElementById('flatpickr-theme');

    btnTheme.addEventListener('click', () => {
        isDarkMode = !isDarkMode;
        
        btnTheme.textContent = btnThemeHome.textContent = isDarkMode ? "🌞" : "🌙";

        // 🌟 核心新增：給 body 貼上/撕下 light-mode 標籤，並同步切換日曆主題！
        if (isDarkMode) {
            document.body.classList.remove('light-mode'); // 撕下標籤 (恢復深色模式)
            
            // 🌟 將日曆切換回「暗黑主題」
            if (flatpickrThemeLink) {
                flatpickrThemeLink.href = "https://npmcdn.com/flatpickr/dist/themes/dark.css";
            }
        } else {
            document.body.classList.add('light-mode');    // 貼上標籤 (觸發淺色模式)
            
            // 🌟 將日曆切換為「淺色預設主題」
            if (flatpickrThemeLink) {
                flatpickrThemeLink.href = "https://cdn.jsdelivr.net/npm/flatpickr/dist/flatpickr.min.css";
            }
        }
        
        // 1. 切換畫布容器與側邊欄的背景顏色
        document.getElementById('canvas-wrapper').style.backgroundColor = isDarkMode ? "#000000" : "#FFFFFF";
        document.getElementById('sidebar').style.backgroundColor = isDarkMode ? "#333333" : "#D2D2D2";
        document.getElementById('sidebar').style.color = isDarkMode ? "#FFFFFF" : "#000000";
        document.querySelectorAll('.control-section h3').forEach(h3 => {
            h3.style.color = isDarkMode ? "#FFFFFF" : "#000000";
        });

        // 🌟 2. 統一更新那 5 顆「靜態工具按鈕」的底色
        let defaultBg = isDarkMode ? "#444444" : "#E0E0E0";
        let defaultBorder = isDarkMode ? "#555555" : "#CCCCCC";
        let defaultText = isDarkMode ? "#CCCCCC" : "#000000";

        document.querySelectorAll('#sidebar .pill-btn').forEach(btn => {
            // 排除路線按鈕與車種按鈕 (車種按鈕有綁定 _updateStyle)，剩下的就是那 5 顆！
            if (!btn.closest('#route-type-container') && !btn._updateStyle) {
                btn.style.backgroundColor = defaultBg;
                btn.style.borderColor = defaultBorder;
                btn.style.color = defaultText;
            }
        });
        
        // 3. 觸發所有「動態按鈕」重新讀取日/夜色碼
        if (window.updateRouteButtons) window.updateRouteButtons();
        document.querySelectorAll('#train-type-container .pill-btn').forEach(btn => {
            if(btn._updateStyle) btn._updateStyle();
        });
        // 同步更新群組全選/全取消按鈕樣式
        if (window._allGroupUpdateFns) window._allGroupUpdateFns.forEach(fn => fn());

        // ==========================================
        // 🌟 核心修復：在重新渲染面板前，先「記住」目前的展開狀態與滾動進度！
        // ==========================================
        const panel = document.getElementById('bottom-bar');
        const isExpanded = panel ? panel.classList.contains('expanded') : false; 

        const scrollContainer = document.getElementById('bottom-scroll-container');
        let savedScrollLeft = scrollContainer ? scrollContainer.scrollLeft : 0;
        let savedScrollTop = scrollContainer ? scrollContainer.scrollTop : 0; // 🌟 補上這行：記住「上下」滾動進度！

        if (selectedStation) {
            updateBottomPanelStation(selectedStation);
        }
        else if (selectedTrain) {
            updateBottomPanel(selectedTrain);
        }

        // ==========================================
        // 🌟 重新抓取剛畫好的新面板，把展開狀態與滾動進度「還給」它！
        // ==========================================
        const newPanel = document.getElementById('bottom-bar');
        if (newPanel && isExpanded) {
            newPanel.classList.add('expanded'); 
        }

        const newScrollContainer = document.getElementById('bottom-scroll-container');
        if (newScrollContainer) {
            newScrollContainer.scrollLeft = savedScrollLeft;
            newScrollContainer.scrollTop = savedScrollTop; // 🌟 補上這行：還原「上下」滾動進度！
        }

        // 4. 重繪畫布（在首頁時還沒有運行圖）
        if (document.getElementById('landing-page').style.display === 'none') redrawAll();
    });
}
bindThemeToggle();

// ==========================================
// 🌟 視角自動適應 (完美結合環狀防護網與無極限拉伸)
// ==========================================
function autoFitScale() {
    const wrapper = document.getElementById('canvas-wrapper');
    if (!wrapper || typeof loopKm === 'undefined' || loopKm <= 0) return;

    let presetKey = currentRouteView; 
    let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";
    
    // 🌟 1. 讀取自訂拉伸比例 (預設 1.0)
    let customRatio = settings?.view_presets?.[presetKey]?.stretch_ratio || 1.0;

    let targetScaleY = 2.0; 

    // 🌟 2. 重新計算基礎 Y 軸比例
    if (isCircular) {
        // 環狀線不需要被強迫撐滿螢幕！給它一個舒適的預設值。
        // 大阪環狀線會因為這樣，自然地在螢幕上呈現出 2~3 圈的完美循環。
        targetScaleY = 15.0 * customRatio;
    } else {
        // 直線路線：剛好佔滿畫面 90%
        targetScaleY = ((wrapper.clientHeight * 0.9) / loopKm) * customRatio;
    }

    if (settings?.view_presets?.[presetKey]?.default_scale_y !== undefined) {
        targetScaleY = settings.view_presets[presetKey].default_scale_y;
    }

    CONFIG.scaleY = Math.min(Math.max(targetScaleY, 0.5), 100);

    // 🌟 3. 處理 X 軸 (時間軸) 比例，維持優雅的傾斜度
    let timeStretchRatio = 0.4;
    if (settings && settings.time_stretch_ratio !== undefined) {
        timeStretchRatio = settings.time_stretch_ratio;
    }
    if (settings?.view_presets?.[presetKey]?.time_stretch_ratio !== undefined) {
        timeStretchRatio = settings.view_presets[presetKey].time_stretch_ratio;
    }

    // 有些段縮放過（scale）：時間軸仍照實際里程的比例，不跟著縱向放大
    const lines = settings?.view_presets?.[presetKey]?.lines || [];
    if (lines.some(l => l.scale)) {
        const realKm = getProcessedSegments(lines, topology)
            .reduce((sum, d) => sum + Math.abs(d.stations[d.stations.length - 1].km - d.stations[0].km) + d.gap, 0);
        if (realKm > 0) timeStretchRatio *= loopKm / realKm;
    }

    CONFIG.scaleX = CONFIG.scaleY * timeStretchRatio;

    // 🌟 4. 核心防護：徹底移除「強迫 26 小時塞進螢幕」的毒瘤！
    // 讓使用者可以自由橫向滾動，不再把火車擠成垂直線！
    const _minScaleX = (wrapper.clientWidth * 0.75 - CONFIG.paddingLeft) / 1560;

    if (_minScaleX > 0 && CONFIG.scaleX < _minScaleX) {
        CONFIG.scaleX = _minScaleX;
    }

    CONFIG.scaleY_fit = CONFIG.scaleY;
    CONFIG.scaleX_fit = CONFIG.scaleX;
}

// ==========================================
// 🌟 車站全網雷達：找出「真正有畫出該車站」的路線 (防區間截取Bug版)
// ==========================================
function findPresetsForStation(stationKeyword) {
    let foundPresets = [];

    for (const [presetKey, presetData] of Object.entries(settings.view_presets)) {
        let hasStation = false;
        let selectedSegments = presetData.lines || [];

        // 🌟 使用智慧整理器，精準過濾掉被截斷的車站
        let segmentsData = getProcessedSegments(selectedSegments, topology);

        segmentsData.forEach(data => {
            let stationsToDraw = data.stations;
            if (stationsToDraw.some(st => st.name === stationKeyword || st.id === stationKeyword)) {
                hasStation = true;
            }
        });

        if (hasStation) {
            foundPresets.push({
                id: presetKey,
                name: presetData.name
            });
        }
    }
    
    return foundPresets;
}

// ==========================================
// 🌟 智慧視角跳轉：雙軸精準對焦 + 座標雷達版
// ==========================================
function focusStationOnCanvas(stationId, stationName, targetMinutes = null, _retried = false) {
    if (!lookupY[stationId] || lookupY[stationId].length === 0) {
        // 已換過一次視圖仍找不到這站（如 findPresetsForStation 以站名找到同名他站的視圖）→ 停止，
        // 否則會在視圖間無限遞迴、頁面卡死
        if (_retried) return;
        let availableRoutes = findPresetsForStation(stationId);
        if (!availableRoutes || availableRoutes.length === 0) {
            availableRoutes = findPresetsForStation(stationName);
        }

        if (!availableRoutes || availableRoutes.length === 0) return;

        let targetRoute = availableRoutes[0];
        if (targetRoute.id === currentRouteView) {
            if (availableRoutes.length > 1) targetRoute = availableRoutes[1]; 
            else return; 
        }

        handleRouteSwitch(targetRoute.id);
        focusStationOnCanvas(stationId, stationName, targetMinutes, true);
        return; 
    }

    let targetY = lookupY[stationId][0].y;
    const wrapper = document.getElementById('canvas-wrapper');
    let screenH = wrapper ? wrapper.clientHeight : canvas.height;
    let screenW = wrapper ? wrapper.clientWidth : canvas.width;
    
    camera.y = Math.round(targetY - (screenH / 2));

    if (targetMinutes !== null) {
        let targetX = timeToX(targetMinutes);
        camera.x = Math.round(targetX - (screenW / 2));
    }

    clampCamera();
    checkInfiniteScroll();

    requestAnimationFrame(() => {
        redrawAll();
    });
}
// ==========================================
// 核心限制函數：禁止攝影機滑出邊界 (包含上下黑洞防護)
// ==========================================
function clampCamera() {
    const wrapper = document.getElementById('canvas-wrapper');
    if (!wrapper) return;
    const wrapperW = wrapper.clientWidth;
    const wrapperH = wrapper.clientHeight; // 🌟 記得抓取螢幕高度

    // --- X 軸限制 (左右) ---
    const contentWidth = 1560 * CONFIG.scaleX;
    const minX = CONFIG.paddingLeft - SIDE_MARGIN;
    const maxX = CONFIG.paddingLeft + contentWidth - wrapperW + SIDE_MARGIN;

    if (contentWidth + (SIDE_MARGIN * 2) < wrapperW) {
        camera.x = minX; 
    } else {
        if (camera.x < minX) camera.x = minX;
        if (camera.x > maxX) camera.x = maxX;
    }

    // --- 🌟 Y 軸限制 (上下，防止出現巨大留空) ---
    let presetKey = currentRouteView; 
    let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";
    
    if (!isCircular) {
        const contentHeight = loopKm * CONFIG.scaleY;
        const minY = -50; // 允許畫布頂端多 50px 留白 (剛好放時間標籤)
        const maxY = CONFIG.paddingTop + contentHeight - wrapperH + 50;

        // 如果地圖的高度比你的螢幕還要矮
        if (contentHeight + 100 < wrapperH) {
            camera.y = minY; // 強制貼齊上方，不准亂跑
        } else {
            // 如果地圖很高，就執行上下撞牆限制
            if (camera.y < minY) camera.y = minY;
            if (camera.y > maxY) camera.y = maxY;
        }
    }
}

// ==========================================
// 瞬移補償：讓攝影機永遠保持在「中間那一圈」
// ==========================================
function checkInfiniteScroll() {
    if (!(loopHeight > 0)) return;

    let presetKey = currentRouteView; 
    let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";
    if (!isCircular) return;

    const centerPoint = CONFIG.paddingTop + loopHeight;

    // 🌟 核心升級：不管偏離多遠，直接用數學計算偏差圈數，瞬間拉回中間！
    let diff = camera.y - centerPoint;
    let offsetCopies = Math.round(diff / loopHeight);
    
    if (offsetCopies !== 0) {
        camera.y -= offsetCopies * loopHeight;
    }
    
    camera.y = Math.round(camera.y);
}

// ==========================================
// 💻 電腦滑鼠 + 📱 手機觸控 (分流雙軌最穩版)
// ==========================================
function setupCanvasInteractions() {
    const wrapper = document.getElementById('canvas-wrapper');
    const canvas = document.getElementById('diaCanvas');
    if (!wrapper || !canvas) return;

    // 🌟 核心防修復：如果已經綁定過，就直接退場，不要重複綁定到 window 上！
    if (isInteractionsBound) return; 
    isInteractionsBound = true;

    // 嚴格禁止手機原生滑動與雙擊放大
    wrapper.style.touchAction = 'none';

    let isDragging = false;
    let startMouseX = 0, startMouseY = 0;
    let startCameraX = 0, startCameraY = 0;

    // ==========================================
    // 🛠️ 共用邏輯：計算縮放
    // ==========================================
    const applyZoom = (zoom, mouseX, mouseY) => {
        const wrapperW = wrapper.clientWidth;
        const wrapperH = wrapper.clientHeight;
        const currentCamX = Math.round(camera.x);
        const currentCamY = Math.round(camera.y);

        const dataX = (currentCamX + mouseX - CONFIG.paddingLeft) / CONFIG.scaleX;
        const dataY = (currentCamY + mouseY - CONFIG.paddingTop) / CONFIG.scaleY;

        let safeLoopKm = (typeof loopKm !== 'undefined' && loopKm > 0) ? loopKm : 1;
        let safeMargin = (typeof SIDE_MARGIN !== 'undefined') ? SIDE_MARGIN : 0;

        // ==========================================
        // 🌟 修復三：防呆極限，防止縮太小導致寬度變負數，畫面崩潰
        // ==========================================
        let availableWidth = Math.max(wrapperW - safeMargin * 2, 400); 
        const minScaleX = availableWidth / 1560;

        let presetKey = currentRouteView;
        let isCircular = settings?.view_presets?.[presetKey]?.view_type === "CIRCULAR";

        // 🌟 徹底解除環狀線的縮小封印！
        // 讓所有路線都能自由縮小到最初適應比例的 20% (可以看到好幾圈)
        const minScaleY = (CONFIG.scaleY_fit && CONFIG.scaleY_fit > 0)
            ? CONFIG.scaleY_fit * 0.2
            : (wrapperH / 2) / safeLoopKm;

        if (zoom < 1) {
            let minAllowedZoom = Math.max(minScaleX / CONFIG.scaleX, minScaleY / CONFIG.scaleY);
            if (minAllowedZoom > 1) minAllowedZoom = 1;
            if (zoom < minAllowedZoom) zoom = minAllowedZoom;
        }

        CONFIG.scaleX *= zoom;
        CONFIG.scaleY *= zoom;

        let targetX = (CONFIG.paddingLeft + dataX * CONFIG.scaleX) - mouseX;
        let targetY = (CONFIG.paddingTop + dataY * CONFIG.scaleY) - mouseY;

        const minLimitX = CONFIG.paddingLeft - safeMargin;
        const contentWidth = 1560 * CONFIG.scaleX;
        const maxLimitX = CONFIG.paddingLeft + contentWidth - wrapperW + safeMargin;

        if (contentWidth + (safeMargin * 2) <= wrapperW + 1) {
            camera.x = minLimitX;
        } else {
            camera.x = Math.max(minLimitX, Math.min(targetX, maxLimitX));
        }

        camera.y = targetY;
        camera.x = Math.round(camera.x);
        camera.y = Math.round(camera.y);

        if (typeof loopKm !== 'undefined' && loopKm > 0) loopHeight = loopKm * CONFIG.scaleY;
        if (typeof checkInfiniteScroll === 'function') checkInfiniteScroll();
        
        if (typeof requestRedraw === 'function') requestRedraw();
        else if (typeof redrawAll === 'function') redrawAll();
    };

    // ==========================================
    // 🎯 共用邏輯：點擊判定
    // ==========================================
    const executeClick = (clientX, clientY) => {
        const rect = canvas.getBoundingClientRect();
        const worldX = (clientX - rect.left) + camera.x;
        const worldY = (clientY - rect.top) + camera.y;
        const wrapperW = wrapper.clientWidth;

        let closestTrain = null, minDistance = 15; 

        // --- 1. 掃描火車 ---
        if (typeof timetable !== 'undefined') {
            for (let train of timetable) {
                if (typeof activeTrainTypes !== 'undefined' && !activeTrainTypes.has(train.type)) continue;

                if (selectedStation) {
                    let stopsHere = false;
                    if (train.segments) {
                        for (let seg of train.segments) {
                            for (let i = 0; i < seg.s.length; i++) {
                                if (String(seg.s[i]) === String(selectedStation) && seg.v[i] !== 2) {
                                    stopsHere = true; break;
                                }
                            }
                            if (stopsHere) break;
                        }
                    }
                    if (!stopsHere) continue; 
                }

                if (!train._hitPoints) continue;
                for (let i = 0; i < train._hitPoints.length - 1; i++) {
                    let p1 = train._hitPoints[i], p2 = train._hitPoints[i+1];
                    if (!p1 || !p2) continue;
                    let dist = getDistanceToSegment(worldX, worldY, p1.x, p1.y, p2.x, p2.y);
                    if (dist < 15 && dist < minDistance) { 
                        minDistance = dist; 
                        closestTrain = train; 
                    }
                }
            }
        }

        // --- 2. 🌟 精準掃描車站 (區分「橫線」與「文字框」) ---
        let closestStationLineId = null; 
        let closestStationTextId = null;
        let minStationDist = 12; 
        let isCircular = settings?.view_presets?.[currentRouteView]?.view_type === "CIRCULAR";
        if (typeof lookupY !== 'undefined') {
            // 借用畫筆來測量站名文字的真實寬度
            const tempCtx = canvas.getContext('2d');
            tempCtx.font = "bold 16px 'GlowSans', sans-serif";
            const { copyStart, copyEnd } = isCircular
                ? getCircularCopyRange(loopHeight, camera.y - 100, camera.y + wrapper.clientHeight + 100)
                : { copyStart: 0, copyEnd: 0 };

            for (let st_id in lookupY) {
                let stName = getStationName(st_id);
                let textWidth = tempCtx.measureText(stName).width; // 量測文字寬度

                for (let opt of lookupY[st_id]) {
                    for (let copy = copyStart; copy <= copyEnd; copy++) {
                        let offsetY = isCircular ? ((copy * loopHeight) + CONFIG.paddingTop + loopHeight) : CONFIG.paddingTop;
                        let stationY = opt.y + offsetY;
                        
                        // 偵測 A：是否點在車站橫線上
                        if (Math.abs(worldY - stationY) < minStationDist) {
                            minStationDist = Math.abs(worldY - stationY);
                            closestStationLineId = st_id;
                        }

                        // 偵測 B：是否「精準」點擊在浮動文字框內！(高度容錯給 15px)
                        if (Math.abs(worldY - stationY) <= 15) {
                            // 左側文字座標範圍
                            let labelXLeft = Math.max(0, camera.x + 10);
                            let leftBound = labelXLeft - 5;
                            let rightBound = labelXLeft + textWidth + 15;

                            const rX = camera.x + wrapperW - 10;
                            const hitRight = worldX >= rX - textWidth - 15 && worldX <= rX + 5;
                            if ((worldX >= leftBound && worldX <= rightBound) || hitRight) {
                                closestStationTextId = st_id;
                            }
                        }
                    }
                }
            }
        }

        // --- 3. 🌟 終極權重裁決 ---
        if (closestStationTextId) {
            selectedStation = closestStationTextId; 
            selectedTrain = null;
            let stName = getStationName(closestStationTextId);
            window.updateSearchInputText(stName); // 🌟 同步文字
            // 🌟 寫入歷史紀錄
            SearchHistoryManager.add({ type: 'station', id: closestStationTextId, keyword: stName, displayHtml: `<span class="search-item-badge badge-station">車站</span> <span style="margin-left: 8px;">${stName}</span>` });
            if (typeof updateBottomPanelStation === 'function') updateBottomPanelStation(selectedStation);

        } else if (closestTrain) {
            // 🌟 核心修復：不再走捷徑！統一交給正規引擎，並開啟防跳動(true)
            let tNo = closestTrain.no || closestTrain.train_no || closestTrain.id;
            window.triggerSelectTrain(tNo, true, true);

        } else if (closestStationLineId) {
            selectedStation = closestStationLineId; 
            selectedTrain = null;
            let stName = getStationName(closestStationLineId);
            window.updateSearchInputText(stName); // 🌟 同步文字
            // 🌟 寫入歷史紀錄
            SearchHistoryManager.add({ type: 'station', id: closestStationLineId, keyword: stName, displayHtml: `<span class="search-item-badge badge-station">車站</span> <span style="margin-left: 8px;">${stName}</span>` });
            if (typeof updateBottomPanelStation === 'function') updateBottomPanelStation(selectedStation);

        } else {
            selectedTrain = null; 
            selectedStation = null;
            if (activeRouteFilterTrains === null) {
                window.updateSearchInputText(''); 
            }
            if (typeof updateBottomPanel === 'function') updateBottomPanel(null);
        }

        if (typeof redrawAll === 'function') redrawAll();
    };

    // ==========================================
    // 💻 [電腦專區] 標準滑鼠事件 (Mouse)
    // ==========================================
    wrapper.addEventListener('mousedown', (e) => {
        isDragging = true;
        startMouseX = e.clientX; startMouseY = e.clientY;
        startCameraX = camera.x; startCameraY = camera.y;
        wrapper.style.cursor = 'grabbing';
    });

    // ==========================================
    // 💬 Hover 提示框：顯示站名 / 車種+車次
    let hoverTooltipEl = null;
    function updateHoverTooltip(clientX, clientY) {
        let text = "";
        if (hoveredTrain) {
            let trainNo = String(hoveredTrain.no || hoveredTrain.train_no || hoveredTrain.id || "").split('|')[0];
            let showType = !(settings && settings.show_train_type === false);
            let showId = !(settings && settings.show_train_id === false);
            text = [showType ? (hoveredTrain.type || "") : "", showId ? trainNo : ""].filter(Boolean).join(" ");
        } else if (hoveredStation) {
            text = getStationName(hoveredStation);
        }
        if (!hoverTooltipEl) {
            hoverTooltipEl = document.createElement('div');
            hoverTooltipEl.style.cssText = "position:fixed;pointer-events:none;z-index:9999;padding:3px 8px;border-radius:6px;font:bold 13px 'GlowSans',sans-serif;white-space:nowrap;display:none;box-shadow:0 2px 6px rgba(0,0,0,0.3);";
            document.body.appendChild(hoverTooltipEl);
        }
        if (!text) { hoverTooltipEl.style.display = 'none'; return; }
        hoverTooltipEl.textContent = text;
        hoverTooltipEl.style.background = isDarkMode ? 'rgba(30,30,30,0.92)' : 'rgba(255,255,255,0.95)';
        hoverTooltipEl.style.color = isDarkMode ? '#fff' : '#222';
        hoverTooltipEl.style.display = 'block';
        let x = clientX + 14, y = clientY + 16;
        const w = hoverTooltipEl.offsetWidth, h = hoverTooltipEl.offsetHeight;
        if (x + w > window.innerWidth - 4) x = clientX - w - 10;
        if (y + h > window.innerHeight - 4) y = clientY - h - 10;
        hoverTooltipEl.style.left = x + 'px';
        hoverTooltipEl.style.top = y + 'px';
    }
    window.addEventListener('mousedown', () => { if (hoverTooltipEl) hoverTooltipEl.style.display = 'none'; });
    document.addEventListener('mouseleave', () => { if (hoverTooltipEl) hoverTooltipEl.style.display = 'none'; });

    // 💻 [電腦版專區] 滑鼠移動事件 (包含拖曳與 Hover 偵測)
    // ==========================================
    window.addEventListener('mousemove', (e) => { 
        if (isDragging) {
            camera.x = startCameraX - (e.clientX - startMouseX);
            camera.y = startCameraY - (e.clientY - startMouseY);
            if (typeof clampCamera === 'function') clampCamera();
            if (typeof requestRedraw === 'function') requestRedraw();
            else redrawAll();
        } else if (e.target === canvas || e.target === wrapper) {
            
            const rect = wrapper.getBoundingClientRect();
            const worldX = (e.clientX - rect.left) + camera.x;
            const worldY = (e.clientY - rect.top) + camera.y;
            const wrapperW = wrapper.clientWidth;

            let hitTrain = null;
            
            // --- 1. 偵測火車 ---
            for (let train of timetable) {
                if (selectedStation) {
                    let stopsHere = false;
                    if (train.segments) {
                        for (let seg of train.segments) {
                            for (let i = 0; i < seg.s.length; i++) {
                                if (String(seg.s[i]) === String(selectedStation) && seg.v[i] !== 2) {
                                    stopsHere = true; break;
                                }
                            }
                            if (stopsHere) break;
                        }
                    }
                    if (!stopsHere) continue; 
                }

                if (!train._hitPoints || train._hitPoints.length < 2) continue; 
                for (let i = 0; i < train._hitPoints.length - 1; i++) {
                    let p1 = train._hitPoints[i], p2 = train._hitPoints[i+1];
                    if (!p1 || !p2) continue; 
                    let dist = getDistanceToSegment(worldX, worldY, p1.x, p1.y, p2.x, p2.y);
                    if (dist < 6) {
                        hitTrain = train; break; 
                    }
                }
                if (hitTrain) break; 
            }

            // --- 2. 🌟 精準偵測車站 (文字框 vs 橫線) ---
            let hitStationLine = null;
            let hitStationText = null;
            let minStationDist = 12; 
            let isCircular = settings?.view_presets?.[currentRouteView]?.view_type === "CIRCULAR";
            if (typeof lookupY !== 'undefined') {
                const tempCtx = canvas.getContext('2d');
                tempCtx.font = "bold 16px 'GlowSans', sans-serif";
                const { copyStart, copyEnd } = isCircular
                    ? getCircularCopyRange(loopHeight, camera.y - 100, camera.y + wrapper.clientHeight + 100)
                    : { copyStart: 0, copyEnd: 0 };

                for (let st_id in lookupY) {
                    let stName = getStationName(st_id);
                    let textWidth = tempCtx.measureText(stName).width;

                    for (let opt of lookupY[st_id]) {
                        for (let copy = copyStart; copy <= copyEnd; copy++) {
                            let offsetY = isCircular ? ((copy * loopHeight) + CONFIG.paddingTop + loopHeight) : CONFIG.paddingTop;
                            let stationY = opt.y + offsetY;
                            
                            // A. 滑鼠碰到車站橫線
                            if (Math.abs(worldY - stationY) < minStationDist) {
                                minStationDist = Math.abs(worldY - stationY);
                                hitStationLine = st_id;
                            }

                            // B. 滑鼠精準碰到站名文字框
                            if (Math.abs(worldY - stationY) <= 15) {
                                let labelXLeft = Math.max(0, camera.x + 10);
                                let leftBound = labelXLeft - 5;
                                let rightBound = labelXLeft + textWidth + 15;

                                const rX2 = camera.x + wrapperW - 10;
                                const hitRight2 = worldX >= rX2 - textWidth - 15 && worldX <= rX2 + 5;
                                if ((worldX >= leftBound && worldX <= rightBound) || hitRight2) {
                                    hitStationText = st_id;
                                }
                            }
                        }
                    }
                }
            }

            // --- 3. 🌟 權重裁決 ---
            let finalHitTrain = null;
            let finalHitStation = null;

            if (hitStationText) {
                // 滑鼠在站名字體上方 -> 絕對車站優先 (無視火車線)
                finalHitStation = hitStationText;
            } else if (hitTrain) {
                // 滑鼠在圖表區，碰到火車 -> 火車優先
                finalHitTrain = hitTrain;
            } else if (hitStationLine) {
                // 滑鼠在圖表區，沒碰到火車 -> 橫線優先
                finalHitStation = hitStationLine;
            }

            // --- 4. 狀態更新與重繪 ---
            let statusChanged = false;
            if (finalHitTrain !== hoveredTrain) { hoveredTrain = finalHitTrain; statusChanged = true; }
            if (finalHitStation !== hoveredStation) { hoveredStation = finalHitStation; statusChanged = true; }

            updateHoverTooltip(e.clientX, e.clientY);

            if (statusChanged) {
                wrapper.style.cursor = (hoveredTrain || hoveredStation) ? 'pointer' : 'grab';
                if (typeof requestRedraw === 'function') requestRedraw();
                else redrawAll();
            }
        } else if (hoverTooltipEl) {
            hoverTooltipEl.style.display = 'none';
        }
    });

    window.addEventListener('mouseup', (e) => {
        if (isDragging) {
            isDragging = false;
            wrapper.style.cursor = 'grab';
            let dist = Math.hypot(e.clientX - startMouseX, e.clientY - startMouseY);
            if (dist < 5) executeClick(e.clientX, e.clientY);
        }
    });

    wrapper.addEventListener('wheel', (e) => {
        e.preventDefault();
        const rect = wrapper.getBoundingClientRect();
        let zoom = e.deltaY > 0 ? 0.9 : 1.1;
        applyZoom(zoom, e.clientX - rect.left, e.clientY - rect.top);
    }, { passive: false });

    // ==========================================
    // 📱 [手機專區] 原生觸控事件 (Touch)
    // ==========================================
    let initialPinchDist = 0;
    let touchMoveDist = 0;
    let lastTouchX = 0, lastTouchY = 0;
    
    // 🌟 新增防護罩變數：記錄剛才是否在雙指縮放
    let wasPinching = false; 

    wrapper.addEventListener('touchstart', (e) => {
        e.preventDefault(); 
        if (e.touches.length === 1) {
            isDragging = true;
            touchMoveDist = 0;
            
            // 如果是真正的「全新單指落下」，解除防護罩
            if (e.touches.length === 1) wasPinching = false; 

            lastTouchX = e.touches[0].clientX;
            lastTouchY = e.touches[0].clientY;
            startMouseX = lastTouchX;
            startMouseY = lastTouchY;
            startCameraX = camera.x;
            startCameraY = camera.y;
        } else if (e.touches.length === 2) {
            isDragging = false;
            
            // 🌟 偵測到兩根手指，立刻開啟「絕對防點擊」防護罩！
            wasPinching = true; 
            
            initialPinchDist = Math.hypot(
                e.touches[0].clientX - e.touches[1].clientX,
                e.touches[0].clientY - e.touches[1].clientY
            );
        }
    }, { passive: false });

    wrapper.addEventListener('touchmove', (e) => {
        e.preventDefault();
        if (isDragging && e.touches.length === 1) {
            let dx = e.touches[0].clientX - startMouseX;
            let dy = e.touches[0].clientY - startMouseY;
            touchMoveDist += Math.abs(dx) + Math.abs(dy); 
            lastTouchX = e.touches[0].clientX;
            lastTouchY = e.touches[0].clientY;

            camera.x = startCameraX - dx;
            camera.y = startCameraY - dy;
            if (typeof clampCamera === 'function') clampCamera();
            if (typeof requestRedraw === 'function') requestRedraw();
            else redrawAll();

        } else if (e.touches.length === 2) {
            let currentDist = Math.hypot(
                e.touches[0].clientX - e.touches[1].clientX,
                e.touches[0].clientY - e.touches[1].clientY
            );
            if (initialPinchDist > 0) {
                let zoomDelta = currentDist / initialPinchDist;
                if (Math.abs(1 - zoomDelta) > 0.02) {
                    let midX = (e.touches[0].clientX + e.touches[1].clientX) / 2;
                    let midY = (e.touches[0].clientY + e.touches[1].clientY) / 2;
                    const rect = wrapper.getBoundingClientRect();
                    applyZoom(zoomDelta, midX - rect.left, midY - rect.top);
                    initialPinchDist = currentDist; 
                }
            }
        }
    }, { passive: false });

    wrapper.addEventListener('touchend', (e) => {
        e.preventDefault();
        if (e.touches.length === 0) { 
            if (isDragging) {
                isDragging = false;
                
                // 🌟 核心防呆：只有在「移動距離很小」且「剛剛沒有在縮放」時，才允許判定為點擊！
                if (touchMoveDist < 20 && !wasPinching) {
                    executeClick(lastTouchX, lastTouchY);
                }
            }
            initialPinchDist = 0;
            wasPinching = false; // 所有手指都離開了，重置防護罩
            
        } else if (e.touches.length === 1) { 
            isDragging = true;
            
            // 🌟 暴力破解法：如果從雙指變單指，強制把累積拖曳距離「灌滿到 999」，
            // 保證這根最後離開的手指，絕對不會被下一階段誤判成點擊！
            touchMoveDist = 999; 
            
            startMouseX = e.touches[0].clientX;
            startMouseY = e.touches[0].clientY;
            startCameraX = camera.x;
            startCameraY = camera.y;
        }
    }, { passive: false });

    // ==========================================
    // ⌨️ 全域鍵盤事件：按下 ESC 取消選取與解除過濾
    // ==========================================
    window.addEventListener('keydown', (e) => {
        // 檢查按下的鍵是不是 ESC
        if (e.key === 'Escape') {
            let needsRedraw = false;

            // 1. 清空火車與車站的選取狀態
            if (selectedTrain || selectedStation) {
                selectedTrain = null;
                selectedStation = null;
                if (typeof updateBottomPanel === 'function') updateBottomPanel(null);
                needsRedraw = true;
            }

            // 🌟 2. 升級：清空搜尋框！
            const searchInput = document.getElementById('search-input');
            const searchResults = document.getElementById('search-results');
            if (searchInput && searchInput.value !== '') {
                searchInput.value = '';
                if (searchResults) searchResults.style.display = 'none';
            }
            
            // 🌟 3. 升級：解除路線過濾模式！
            if (typeof activeRouteFilterTrains !== 'undefined' && activeRouteFilterTrains !== null) {
                activeRouteFilterTrains = null;
                needsRedraw = true;
            }

            // 如果有任何狀態改變，就重繪畫布
            if (needsRedraw) {
                if (typeof requestRedraw === 'function') requestRedraw();
                else if (typeof redrawAll === 'function') redrawAll();
            }
        }
    });
}

function requestRedraw() {
    if (!renderFrame) {
        renderFrame = requestAnimationFrame(() => {
            checkInfiniteScroll();
            redrawAll();
            renderFrame = null;
        });
    }
}

// ==========================================
// 將分鐘數轉換為 HH:MM 格式 (純淨版，支援負數校正)
// ==========================================
function formatTimeDisplay(minutesRaw) {
    if (minutesRaw === undefined || minutesRaw === null || minutesRaw === "") return "--:--";
    
    // 利用 ((x % 1440) + 1440) % 1440 讓負數時間也能完美回到 24 小時制的正確循環
    let wrappedMinutes = ((Math.floor(minutesRaw) % 1440) + 1440) % 1440; 
    
    let hours = Math.floor(wrappedMinutes / 60);
    let mins = wrappedMinutes % 60;
    
    let hStr = hours.toString().padStart(2, '0');
    let mStr = mins.toString().padStart(2, '0');
    
    // 直接回傳純時間，不加任何標籤
    return `${hStr}:${mStr}`; 
}

// ==========================================
// 🎨 色彩輔助：根據給定的數值調亮或調暗 Hex 色碼
// amount 為正數 (例如 50) 變淺/變亮，負數 (例如 -50) 變深/變暗
// ==========================================
function adjustBrightness(hex, amount) {
    // 防呆：如果是 undefined 或不是字串，直接回傳預設色
    if (!hex || typeof hex !== 'string') return '#FFFFFF';
    
    // 去掉 # 字號
    hex = hex.replace(/^#/, '');
    // 支援簡寫型色碼 (例如 #FFF 轉 #FFFFFF)
    if (hex.length === 3) hex = hex.split('').map(c => c + c).join('');

    // 將 Hex 轉換為 10 進位的 R, G, B
    let r = parseInt(hex.substring(0, 2), 16);
    let g = parseInt(hex.substring(2, 4), 16);
    let b = parseInt(hex.substring(4, 6), 16);

    // 🌟 核心數學：加上你的「數字」，並限制在 0 ~ 255 之間
    r = Math.max(0, Math.min(255, r + amount));
    g = Math.max(0, Math.min(255, g + amount));
    b = Math.max(0, Math.min(255, b + amount));

    // 再轉回 16 進位字串並補零，最後加回 #
    return "#" + (1 << 24 | r << 16 | g << 8 | b).toString(16).slice(1).toUpperCase();
}

// ==========================================
// 🧮 數學輔助：計算「點」到「線段」的最短距離
// ==========================================
function getDistanceToSegment(px, py, x1, y1, x2, y2) {
    let l2 = (x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1);
    if (l2 === 0) return Math.sqrt((px - x1) * (px - x1) + (py - y1) * (py - y1));
    let t = ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2;
    t = Math.max(0, Math.min(1, t));
    let projX = x1 + t * (x2 - x1);
    let projY = y1 + t * (y2 - y1);
    return Math.sqrt((px - projX) * (px - projX) + (py - projY) * (py - projY));
}

// ==========================================
// 📖 專屬查字典工具：用 ID 去 segments 裡面挖出 st.name
// ==========================================
function getStationName(st_id) {
    if (!topology || !topology.segments) return st_id; 

    // 翻遍所有的路線段 (segments)
    for (let seg of topology.segments) {
        if (!seg.stations) continue;
        
        // 在這條路線的車站名單中，尋找 ID 相符的車站
        let foundStation = seg.stations.find(st => st.id === st_id);
        
        // 🌟 如果找到了，而且它有 name，就回傳中文站名！
        if (foundStation && foundStation.name) {
            return foundStation.name; 
        }
    }

    // 如果整本字典都翻遍了還是找不到，就退回原本的數字代碼
    return st_id;
}

// 判斷某個站 ID 是否存在於本系統拓樸中（僅 ID 查詢，不做名字比對）
// 車站所在的地區（topology 車站的 area，選用，如「境外」）：有畫在運行圖上、但面板要另外框起來的站
function stationArea(stId) {
    for (const seg of topology?.segments || []) {
        const st = (seg.stations || []).find(x => x.id === stId);
        if (st) return st.area || null;
    }
    return null;
}

function stationExistsInTopology(stId) {
    if (!topology || !topology.segments) return false;
    for (let seg of topology.segments) {
        if (!seg.stations) continue;
        if (seg.stations.some(st => st.id === stId)) return true;
    }
    return false;
}

// ==========================================
// 🌟 專為底部面板按鈕設計的「無縫切換函式」
// ==========================================
window.switchTrainKeepView = (trainNo) => {
    // 🌟 核心修復：交給正規引擎處理 BFS，且防止鏡頭跳動！
    window.triggerSelectTrain(trainNo, false, true);
};

// ==========================================
// 🎨 更新底部列車資訊面板 (對接現有的 bottom-bar)
// ==========================================
function updateBottomPanel(train) {
    const panel = document.getElementById('bottom-bar'); 
    if (!panel) return;

    // 如果沒有選中火車，恢復你原本寫的預設提示文字
    if (!train) {
        panel.innerHTML = `
            <div style="display: flex; align-items: center; width: 100%;">
                <h2 style="margin: 0 20px 0 0; font-size: 24px; color: var(--panel-text-main);">列車資訊</h2>
                <span style="font-size: 18px; color: var(--panel-text-sub);">點選列車或車站以顯示資訊</span>
            </div>
        `;
        // 🌟 核心修復：在 return 退出之前，強制拔除展開狀態，讓抽屜降下來！
        panel.classList.remove('expanded'); 
        return;
    }

    // 1. 取得車次與顏色
    let rawNo = train.no || train.train_no || train.id || "未知";
    let trainNo = String(rawNo).split('|')[0];
    let trainType = train.type || "";
    
    let trainColor = "#888888"; 
    let _typeColors = getTrainColorValue(trainType);
    if (_typeColors) {
        let typeColors = _typeColors;
        if (isDarkMode) {
            trainColor = typeColors[0]; 
        } else {
            // 🌟 一樣補上白字防呆機制
            let baseColor = typeColors[0].toUpperCase();
            trainColor = typeColors[1] || ((baseColor === '#FFFFFF' || baseColor === '#FFF' || baseColor === 'WHITE') ? '#222222' : typeColors[0]);
        }
    }

    // ==========================================
    // 🌟 核心升級：支援 show_train_type 與 show_train_id 自由開關
    // ==========================================
    let showType = !(settings && settings.show_train_type === false); // 預設 true
    let showId = !(settings && settings.show_train_id === false);     // 預設 true

    let displayTitle = "";
    if (showType && showId) {
        displayTitle = `${trainType} ${trainNo}`;
    } else if (showType && !showId) {
        displayTitle = `${trainType}`; // 👈 南海模式：只顯示「区間急行」
    } else if (!showType && showId) {
        displayTitle = `${trainNo}`;   // 只顯示車次
    } else {
        displayTitle = "列車";         // 兩個都關掉的保底防呆
    }

    // ==========================================
    // 🌟 新增：找出它的伴侶車，做成精美的快捷按鈕 (支援直通與併結)
    // ==========================================
    let partnerHtml = "";

    // 反向找「把 train 當 direct 後段」的前段車（single-direction coupling 補丁）
    const _findDirectPredecessor = (t) => {
        if (!t.segments || t.segments.length === 0) return null;
        let tNo = String(t.no || t.train_no || t.id);
        let tFirstSt = String(t.segments[0].s[0]);
        return timetable.find(pt => {
            if (!pt.coupled_with || !pt.segments || pt.segments.length === 0) return false;
            let ptLast = pt.segments[pt.segments.length - 1];
            if (String(ptLast.s[ptLast.s.length - 1]) !== tFirstSt) return false;
            return pt.coupled_with.some(c => c.action === "direct" && String(c.train_id) === tNo);
        });
    };

    const _pColor = (pTrain) => {
        let c = getTrainColorValue(pTrain.type);
        return c ? c[0] : "#888888";
    };

    // 跨公司直通、各區間種別不同的車（_types：依行駛順序的 [種別, 公司簡稱]）→ 標題前後接上他社區間的種別
    const _withThrough = (t, chip) => {
        if (!t._types || !showType) return chip;
        const member = composeMembers.find(m => m.key === t._member);
        const mine = (member ? member.settings : settings).short_name;
        let at = t._types.findIndex(([, company]) => company === mine);
        if (at < 0) at = Math.max(0, t._types.findIndex(([type]) => type === t.type));
        const line = `<div style="width:8px; height:2px; background:#888; flex-shrink:0; margin:0 4px;"></div>`;
        const part = ([type, company]) => {
            const c = getTrainColorValue(type) || settings.through_color?.[type];
            const color = c ? (isDarkMode ? c[0] : c[1] || c[0]) : '#888888';
            return `<div style="white-space:nowrap; font-size:18px; font-weight:700; color:${color}; opacity:0.85;">${type}<span style="font-size:13px;">（${company}）</span></div>`;
        };
        const row = (html, wrap) => `<div style="display:flex; align-items:center;${wrap}">${html}</div>`;
        // 太長時整段換到下一行，不從中間切斷
        return row(t._types.slice(0, at).map(x => row(part(x) + line, '')).join('') + chip +
            t._types.slice(at + 1).map(x => row(line + part(x), '')).join(''), ' flex-wrap:wrap;');
    };

    if (train.coupled_with && train.coupled_with.length > 0) {
        train.coupled_with.forEach(c => {
            let pTrain = timetable.find(t => String(t.no || t.train_no || t.id) === String(c.train_id));
            if (pTrain) {
                let pColor = _pColor(pTrain);
                let cleanPno = String(pTrain.no).split('|')[0];
                if (c.action === "split" || c.action === "merge") {
                    partnerHtml += `
                        <span style="..." onclick="event.stopPropagation(); window.switchTrainKeepView('${pTrain.no}')">
                            🔗 併結 ${pTrain.type} ${cleanPno}
                        </span>
                    `;
                } else if (c.action === "direct") {
                    partnerHtml += `
                        <span style="..." onclick="event.stopPropagation(); window.switchTrainKeepView('${pTrain.no}')">
                            ➡️ 直通 ${pTrain.type} ${cleanPno}
                        </span>
                    `;
                }
            }
        });
    }
    // 單向 coupling：向前找前段車（如 普通 4140 找到 関空快速 4140M）
    const predTrain = _findDirectPredecessor(train);
    // 只要找到前段車，且 train 的 coupled_with 沒有反指回前段車（避免重複顯示），就加入
    const _predAlreadyShown = predTrain && train.coupled_with &&
        train.coupled_with.some(c => String(c.train_id) === String(predTrain.no || predTrain.train_no));
    if (predTrain && !_predAlreadyShown) {
        let cleanPno = String(predTrain.no).split('|')[0];
        // 前段車用 ⬅️ 表示「来自該車直通而來」
        let predBadge = `
            <span style="..." onclick="event.stopPropagation(); window.switchTrainKeepView('${predTrain.no}')">
                ⬅️ 前段 ${predTrain.type} ${cleanPno}
            </span>
        `;
        // 同時顯示前段車的 split 伴侶（如 紀州路快速）
        if (predTrain.coupled_with) {
            predTrain.coupled_with.forEach(c => {
                if (c.action !== "split" && c.action !== "merge") return;
                let sp = timetable.find(t => String(t.no || t.train_no || t.id) === String(c.train_id));
                if (sp) {
                    let spNo = String(sp.no).split('|')[0];
                    predBadge += `
                        <span style="..." onclick="event.stopPropagation(); window.switchTrainKeepView('${sp.no}')">
                            🔗 併結 ${sp.type} ${spNo}
                        </span>
                    `;
                }
            });
        }
        partnerHtml = predBadge + partnerHtml;
    }

    // ==========================================
    // 🌟 核心升級：建立「直通車次鏈」，自動向前後雙向串接並排序！
    // ==========================================
    let displayTrains = [];
    let visitedNos = new Set();
    let queue = [train]; // 從你點擊的這班車開始往外找

    // 1. 雙向抓取所有直通家族成員 (BFS 廣度優先搜尋)
    while (queue.length > 0) {
        let curr = queue.shift();
        let currId = String(curr.no || curr.train_no || curr.id);

        if (!visitedNos.has(currId)) {
            visitedNos.add(currId);
            displayTrains.push(curr);

            // Forward：curr.coupled_with → direct 後段
            if (curr.coupled_with) {
                curr.coupled_with.forEach(c => {
                    if (c.action === "direct") {
                        let partner = timetable.find(t => String(t.no || t.train_no || t.id) === String(c.train_id));
                        if (partner && !visitedNos.has(String(partner.no || partner.train_no || partner.id))) {
                            queue.push(partner);
                        }
                    }
                });
            }

            // Backward（single-direction coupling 補丁）：找「把 curr 當 direct 後段」的前段車
            const pred = _findDirectPredecessor(curr);
            if (pred && !visitedNos.has(String(pred.no || pred.train_no || pred.id))) {
                queue.push(pred);
            }
        }
    }

    

    // 2. 依據每台車第一站的「發車時間」由小到大排序 (確保物理順序正確)
    displayTrains.sort((a, b) => {
        let getStartTime = (tr) => {
            if (!tr.segments || tr.segments.length === 0) return 9999;
            // 抓這台車第一站的時間
            let firstTime = tr.segments[0].t[0] !== null ? tr.segments[0].t[0] : tr.segments[0].t[1];
            // 處理跨夜修正 (凌晨時段加 1440 確保它排在晚上後面)
            return (firstTime < 240) ? firstTime + 1440 : firstTime;
        };
        return getStartTime(a) - getStartTime(b);
    });

    // ==========================================
    // 同路線循環直通偵測（如大阪環状線每班接續的車）
    // 條件：直通鏈中有任一班車的起站 == 終站（環狀列車）
    // 這類不展開全鏈，改為只顯示本班停靠站 + 左右導覽按鈕
    // 跨路線直通（如 はるか 京都→関西空港）維持原本合併顯示
    // ==========================================
    const isSameRouteChain = displayTrains.length > 1 && displayTrains.some(t => {
        if (!t.segments || t.segments.length === 0) return false;
        const fSt = String(t.segments[0].s[0]);
        const lSeg = t.segments[t.segments.length - 1];
        return fSt === String(lSeg.s[lSeg.s.length - 1]);
    });

    let chainPrev = null, chainNext = null;
    if (isSameRouteChain) {
        const myIdx = displayTrains.findIndex(t => String(t.no) === String(train.no));
        chainPrev = myIdx > 0 ? displayTrains[myIdx - 1] : null;
        chainNext = myIdx < displayTrains.length - 1 ? displayTrains[myIdx + 1] : null;
        // 覆寫 partnerHtml：改為前後班次導覽按鈕
        const navStyle = `cursor:pointer; font-size:clamp(11px,2.5vw,14px); padding:3px 10px; border-radius:12px; background:rgba(255,255,255,0.12); display:inline-block; margin:0 4px; vertical-align:middle;`;
        partnerHtml = "";
        if (chainPrev) {
            const pNo = String(chainPrev.no).split('|')[0];
            partnerHtml += `<span style="${navStyle}" onclick="event.stopPropagation(); window.switchTrainKeepView('${chainPrev.no}')">← ${chainPrev.type} ${pNo}</span>`;
        }
        if (chainNext) {
            const nNo = String(chainNext.no).split('|')[0];
            partnerHtml += `<span style="${navStyle}" onclick="event.stopPropagation(); window.switchTrainKeepView('${chainNext.no}')">${chainNext.type} ${nNo} →</span>`;
        }
    }

    // 同路線鏈只渲染本班車；跨路線鏈保留完整鏈
    const effectiveDisplayTrains = isSameRouteChain ? [train] : displayTrains;

    // ==========================================
    // 🌟 自動抓取這班車 (含直通後) 的「絕對起點」與「絕對終點」
    // ==========================================
    let mainChainFirstSt = null;
    let mainChainLastSt = null;
    
    if (displayTrains.length > 0 && displayTrains[0].segments && displayTrains[0].segments.length > 0) {
        mainChainFirstSt = String(displayTrains[0].segments[0].s[0]);
        let lastTr = displayTrains[displayTrains.length - 1];
        if (lastTr.segments && lastTr.segments.length > 0) {
            let lastSeg = lastTr.segments[lastTr.segments.length - 1];
            mainChainLastSt = String(lastSeg.s[lastSeg.s.length - 1]);
        }
    }

    // ==========================================
    // 🌟 核心升級：解析併結路段 (自動補齊東京-盛岡等主幹線)
    // ==========================================
    let prefixStops = [];
    let suffixStops = [];

    // 直通鏈的「鏈頭車」與「鏈尾車」(可能不是使用者點擊的那台，例如點 395M 但鏈頭是 4631H)
    let _chainHead = displayTrains.length > 0 ? displayTrains[0] : train;
    let _chainTail = displayTrains.length > 0 ? displayTrains[displayTrains.length - 1] : train;

    // 👉 狀況 A (前段共用路段)：鏈頭車若在其「起站」從伴侶車 split/merge 出來，
    //    補上伴侶車交會點之前的共用停靠 (如紀州路快速 4631H 在日根野前與関空快速 4231M 併結 → 補京橋-日根野)
    if (_chainHead.coupled_with && mainChainFirstSt && mainChainLastSt) {
        let splitInfo = _chainHead.coupled_with.find(c => (c.action === "split" || c.action === "merge") && String(c.station_id) === mainChainFirstSt);
        if (splitInfo) {
            let partner = timetable.find(t => String(t.no || t.train_no || t.id) === String(splitInfo.train_id));
            let splitStId = String(splitInfo.station_id);
            if (partner) {
                // 併結母車本身可能還有直通前段（如 関空快速 4231M ← 普通 4231 天王寺-京橋），
                // 沿 direct 往回收集整條前段鏈，依發車時間排序後一路輸出到 split 點為止
                let prefChain = [];
                let seenPref = new Set();
                let qPref = [partner];
                while (qPref.length > 0) {
                    let cur = qPref.shift();
                    let curId = String(cur.no || cur.train_no || cur.id);
                    if (seenPref.has(curId)) continue;
                    seenPref.add(curId);
                    prefChain.push(cur);
                    let p = _findDirectPredecessor(cur);
                    if (p && !seenPref.has(String(p.no || p.train_no || p.id))) qPref.push(p);
                }
                prefChain.sort((a, b) => {
                    let st = tr => (tr.segments && tr.segments.length) ? (tr.segments[0].t[0] !== null ? tr.segments[0].t[0] : tr.segments[0].t[1]) : 9999;
                    let sa = st(a), sb = st(b);
                    return ((sa < 240 ? sa + 1440 : sa) - (sb < 240 ? sb + 1440 : sb));
                });
                let capturing = true;
                for (let tr of prefChain) {
                    for (let seg of tr.segments) {
                        for (let i = 0; i < seg.s.length; i++) {
                            let currId = String(seg.s[i]);
                            if (currId === splitStId) { capturing = false; break; }
                            if (capturing && seg.v[i] !== 2) {
                                prefixStops.push({
                                    id: seg.s[i], arr: seg.t[i*2], dep: seg.t[i*2+1],
                                    partnerNo: tr.no, partnerType: tr.type
                                });
                            }
                        }
                        if (!capturing) break;
                    }
                    if (!capturing) break;
                }
            }
        }
    }

    // 👉 狀況 B (後段共用路段)：鏈尾車若在其「終站」merge/split 進伴侶車，補上伴侶車交會點之後的共用停靠
    if (_chainTail.coupled_with && mainChainFirstSt && mainChainLastSt) {
        let splitInfo = _chainTail.coupled_with.find(c => (c.action === "split" || c.action === "merge") && String(c.station_id) === mainChainLastSt);
        if (splitInfo) {
            let partner = timetable.find(t => String(t.no || t.train_no || t.id) === String(splitInfo.train_id));
            let splitStId = String(splitInfo.station_id);
            if (partner) {
                let capturing = false;
                for (let seg of partner.segments) {
                    for (let i = 0; i < seg.s.length; i++) {
                        let currId = String(seg.s[i]);
                        // 跳過交會站本身，從下一站開始抓取
                        if (!capturing && currId === splitStId) { capturing = true; continue; }
                        if (capturing && seg.v[i] !== 2) {
                            suffixStops.push({
                                id: seg.s[i], arr: seg.t[i*2], dep: seg.t[i*2+1],
                                partnerNo: partner.no, partnerType: partner.type
                            });
                        }
                    }
                }
            }
        }
    }

    // ==========================================
    // 🌟 將所有停靠站平坦化為單一陣列，方便統一處理
    // ==========================================
    let allStops = [];
    
    // 1. 塞入前段併結路段 (如有)
    allStops.push(...prefixStops);

    // 2. 塞入原本這台車 (含直通) 的主路段
    effectiveDisplayTrains.forEach((tr, trIdx) => {
        if (tr.segments) {
            tr.segments.forEach((seg, segIdx) => {

                for (let i = 0; i < seg.s.length; i++) {
                    if (seg.v[i] === 2) continue; // 跳過通過站
                    
                    let arrRaw = seg.t[i * 2];
                    let depRaw = seg.t[i * 2 + 1];

                    // 直通時間修補 (維持原邏輯)
                    // ==========================================
                    // 🌟 修正：加入「交會站 ID 必須等於自己的終點站」的拓樸學驗證
                    // ==========================================
                    let lastSeg = tr.segments[tr.segments.length - 1];
                    let myLastSt = String(lastSeg.s[lastSeg.s.length - 1]);

                    let isDirectOut = (segIdx === tr.segments.length - 1 && i === seg.s.length - 1 &&
                        tr.coupled_with && tr.coupled_with.some(c => c.action === "direct" && String(c.station_id) === myLastSt &&
                            timetable.some(t => String(t.no || t.train_no || t.id) === String(c.train_id))));

                    if (isDirectOut) {
                        let dInfo = tr.coupled_with.find(c => c.action === "direct" && String(c.station_id) === myLastSt);
                        let nxt = timetable.find(tx => String(tx.no || tx.train_no || tx.id) === String(dInfo.train_id));
                        if (nxt && nxt.segments && nxt.segments.length > 0) {
                            depRaw = nxt.segments[0].t[1] !== undefined && nxt.segments[0].t[1] !== "" ? nxt.segments[0].t[1] : nxt.segments[0].t[0];
                        }
                    }

                    allStops.push({
                        id: seg.s[i],
                        arr: arrRaw,
                        dep: depRaw,
                        otherName: seg.is_other ? (seg.system_name || "其他系統") : stationArea(seg.s[i]),  // 外運營商段（如 JR西日本）或境外的站
                        ownStop: !seg.is_other,
                        otherPath: seg.is_other ? seg.system_path : null,
                        directStartNo: (trIdx > 0 && i === 0) ? tr.no : null // 標記直通起點
                    });
                }
            });
        }
    });

    // 3. 塞入後段併結路段 (如有)
    allStops.push(...suffixStops);

    // ==========================================
    // 🌟 動態更新標題的「絕對起點」與「絕對終點」
    // ==========================================
    let startStationName = "未知";
    let endStationName = "未知";
    // 🌟 略過 other_link 標記（它沒有 id），取真正的首/末停靠站，避免標題顯示 undefined
    let realStops = allStops.filter(s => s.type !== 'other_link');
    if (realStops.length > 0) {
        startStationName = getStationName(realStops[0].id);
        endStationName = getStationName(realStops[realStops.length - 1].id);
    }

    // ==========================================
    // 🌟 2. 組裝車站列表的 HTML (已移除小標籤純淨版)
    // ==========================================
    let stationsHtml = ``;
    let stopCount = 0; 
    let lastStationId = null;

    const _arrow = (color) => `<div class="station-arrow"${color ? ` style="color:${color};opacity:.6;"` : ''}>➔</div>`;
    const _stationCard = (stop) => `
            <div class="train-stop-item" onclick="window.triggerSelectStation('${stop.id}')">
                <div class="ts-col-name">${getStationName(stop.id)}</div>
                <div class="ts-col-arr">${formatTimeDisplay(stop.arr)}</div>
                <div class="ts-col-dep">${formatTimeDisplay(stop.dep)}</div>
            </div>`;
    const _otherStopCard = (stop) => {
        const stName = getStationName(stop.id);
        const inTopo = stationExistsInTopology(stop.id);
        return `<div class="train-stop-item${inTopo ? '' : ' other-op-stop'}"${inTopo ? ` onclick="window.triggerSelectStation('${stop.id}')"` : ''}>
                <div class="ts-col-name">${stName}</div>
                <div class="ts-col-arr">${formatTimeDisplay(stop.arr)}</div>
                <div class="ts-col-dep">${formatTimeDisplay(stop.dep)}</div>
            </div>`;
    };
    const OTHER_COLOR = "#3E8EDB"; // 外運營商（JR西日本）主色

    let si = 0;
    while (si < allStops.length) {
        let stop = allStops[si];

        // 防呆：交會站只印一次
        if (stop.id === lastStationId) { si++; continue; }

        // 外運營商段（如 JR西日本）：把連續同公司的站收進一個標註框
        if (stop.otherName) {
            let gName = stop.otherName, gPath = stop.otherPath, group = [];
            while (si < allStops.length && allStops[si].otherName === gName) {
                const s = allStops[si];
                if (s.id !== lastStationId) {
                    if (!s.ownStop && stationExistsInTopology(s.id)) {
                        // 本系統拓樸內的境界站（如 JR 上郡、阪急 天神橋筋六丁目）：
                        // 不加入藍框，也不更新 lastStationId，
                        // 讓後方的一般段正常渲染它。
                    } else {
                        group.push(s);
                        lastStationId = s.id;
                    }
                }
                si++;
            }
            if (group.length === 0) continue;
            if (stopCount > 0) stationsHtml += _arrow(OTHER_COLOR);
            let inner = group.map((s, i) => (i > 0 ? _arrow(OTHER_COLOR) : '') + _otherStopCard(s)).join('');
            let clickAttr = gPath ? `data-clickable="1" onclick="event.stopPropagation();window.switchToSystem('${gPath}')"` : '';
            let hint = gPath ? ` <span class="other-op-hint">↗&nbsp;運行圖</span>` : '';
            stationsHtml += `
                <div class="other-op-group">
                    <div class="other-op-label" ${clickAttr} title="點擊載入 ${gName} 運行圖">🚆 ${gName}${hint}</div>
                    ${inner}
                </div>`;
            stopCount += group.length;
            continue;
        }

        // 一般（本系統）停靠站
        lastStationId = stop.id;
        if (stopCount > 0) stationsHtml += _arrow();
        stationsHtml += _stationCard(stop);
        stopCount++;
        si++;
    }

    // 3. 塞進 bottom-bar（火車面板）
    // ── 家族全成員 chip row ──────────────────────────────────────────
    let chainNos = '';      // 標題後面接著寫的其他車次（途中只換車次的長名稱列車）
    const _buildFamilyRow = () => {
        if (isSameRouteChain) return '';

        const getNo = t => String(t.no || t.train_no || t.id);
        const findT = id => timetable.find(t => getNo(t) === String(id));

        // ── 1. BFS：收集完整家族 ──
        const fam = new Map();
        const bfsQ = [...displayTrains];
        const pred0 = _findDirectPredecessor(train);
        if (pred0) bfsQ.push(pred0);
        while (bfsQ.length) {
            const t = bfsQ.shift();
            const no = getNo(t);
            if (fam.has(no)) continue;
            fam.set(no, t);
            (t.coupled_with || []).forEach(c => {
                if (c.action !== 'split' && c.action !== 'direct' && c.action !== 'merge') return;
                const nx = findT(c.train_id);
                if (nx && !fam.has(getNo(nx))) bfsQ.push(nx);
            });
            const p = _findDirectPredecessor(t);
            if (p && !fam.has(getNo(p))) bfsQ.push(p);
        }
        
        if (fam.size <= 1) return '';
        // 途中折返而切成數段的同一班車（雪月花）：種別、車次都相同，標題只寫一次
        if (new Set([...fam.values()].map(t => `${t.type} ${getNo(t).split('|')[0]}`)).size === 1) {
            partnerHtml = '';
            return '';
        }
        // 途中只換車次、車種名稱又長（べるもんた）：並排兩個標題放不下，車種只寫一次，車次依行駛順序列在後面
        const members = [...fam.values()];
        if (train.type.length > 12 && members.every(t => t.type === train.type &&
            (t.coupled_with || []).every(c => c.action === 'direct' || c.action === 'direct_from'))) {
            const startOf = t => { const m = t.segments[0].t.find(x => typeof x === 'number'); return m < 240 ? m + 1440 : m; };
            partnerHtml = '';
            chainNos = members.sort((a, b) => startOf(a) - startOf(b)).map(t => {
                const no = `<span style="white-space:nowrap;">${getNo(t).split('|')[0]}</span>`;
                return t === train ? no : `<span style="opacity:0.7;cursor:pointer;" onclick="event.stopPropagation();window.switchTrainKeepView('${getNo(t)}')">${no}</span>`;
            }).join('<wbr>→');
            return '';
        }

        // ==========================================
        // 🌟 2. 物理時間尋根法 (徹底取代舊的 allTargets，無視指標混亂)
        // ==========================================
        let rootCandidates = [...fam.values()];

        rootCandidates.sort((a, b) => {
            const getStart = t => {
                if (!t.segments || !t.segments[0]) return 9999;
                let time = t.segments[0].t[0] !== null ? t.segments[0].t[0] : t.segments[0].t[1];
                return time < 240 ? time + 1440 : time;
            };
            
            let timeA = getStart(a);
            let timeB = getStart(b);

            // 💡 關鍵：如果發車時間一樣 (例如 20:44 東京發車的 159B 與 6159B)
            if (timeA === timeB) {
                // 誰身上帶有「正向指標 (爬蟲留下的)」，誰就優先當族譜源頭！
                let aHasForward = (a.coupled_with || []).some(c => !c._is_backward);
                let bHasForward = (b.coupled_with || []).some(c => !c._is_backward);
                
                if (aHasForward && !bHasForward) return -1;
                if (!aHasForward && bHasForward) return 1;

                return getNo(a).localeCompare(getNo(b)); 
            }
            
            return timeA - timeB; 
        });

        // 永遠選時間最前面的那台車當源頭
        const root = rootCandidates[0] || train;

        // ── 3. 遞迴建構拓樸樹 ──
        const buildNode = (t, vis) => {
            const no = getNo(t);
            if (vis.has(no)) return null; // 防無窮迴圈
            vis.add(no);
            
            const node = { train: t, next: null, splits: [], merges: [] };
            
            (t.coupled_with || []).forEach(c => {
                if (c._is_backward) return; // 🌟 嚴格遵守時間單向流動，不往回畫
                
                const partner = findT(c.train_id);
                if (!partner || vis.has(getNo(partner))) return;
                
                if (c.action === 'direct') {
                    node.next = buildNode(partner, vis);
                } else if (c.action === 'split') {
                    const child = buildNode(partner, new Set(vis));
                    if (child) node.splits.push(child);
                } else if (c.action === 'merge') {
                    const child = buildNode(partner, new Set(vis));
                    if (child) node.merges.push(child); 
                }
            });
            return node;
        };
        
        const tree = buildNode(root, new Set());
        if (!tree) return '';

        // ==========================================
        // 🌟 4. UI 膠囊產生器 (後面的程式碼維持不變...)
        // ==========================================

        // ==========================================
        // 🌟 4. UI 膠囊產生器
        // ==========================================
        const selectedNo = getNo(train);
        const mkChip = (t) => {
            let tNo = getNo(t);
            let isSelected = tNo === selectedNo;
            let tColor = _pColor(t);
            let cleanNo = tNo.split('|')[0];
            let label = (showType && showId) ? `${t.type} ${cleanNo}`
                      : showType ? (t.type || '')
                      : showId ? cleanNo
                      : '列車';
            
            if (isSelected) {
                return `<div style="display:inline-block; white-space:nowrap; font-size:clamp(20px, 5vw, 26px); font-weight:900; color:${tColor}; letter-spacing:1px; cursor:default; margin: 0 4px;">${label}</div>`;
            } else {
                return `<div style="display:inline-block; white-space:nowrap; font-size:18px; font-weight:700; color:${tColor}; cursor:pointer; opacity:0.85; transition:opacity 0.2s;" onclick="event.stopPropagation();window.switchTrainKeepView('${tNo}')" onmouseover="this.style.opacity='1'" onmouseout="this.style.opacity='0.85'">${label}</div>`;
            }
        };

        let lineColor = isDarkMode ? '#666' : '#CCC';

        // ── 5. CSS Flexbox 幾何對齊渲染引擎 (終極雙向 Grid 無縫對齊版) ──
        // ==========================================
        // 🌟 終極大一統：智慧型拓樸渲染引擎 (上行匯合支援 + 族譜診斷版)
        // ==========================================
        const renderNodeToHtml = (node) => {
            if (!node) return '';

            let chipHtml = _withThrough(node.train, mkChip(node.train));
            let lineColor = '#888'; 

            const getStartSta = (t) => {
                if (t?.data && t.data.length > 0) return t.data[0].sta || t.data[0].name;
                if (t?.stops && t.stops.length > 0) return t.stops[0].sta || t.stops[0].name;
                if (t?.segments && t.segments.length > 0) {
                    let firstSeg = t.segments[0];
                    if (firstSeg.s && firstSeg.s.length > 0) return firstSeg.s[0];
                    return firstSeg.source?.id || firstSeg.source?.sta || firstSeg.source?.name;
                }
                return "unknown_start_" + (t?.no || Math.random());
            };

            const getEndSta = (t) => {
                if (t?.data && t.data.length > 0) return t.data[t.data.length - 1].sta || t.data[t.data.length - 1].name;
                if (t?.stops && t.stops.length > 0) return t.stops[t.stops.length - 1].sta || t.stops[t.stops.length - 1].name;
                if (t?.segments && t.segments.length > 0) {
                    let lastSeg = t.segments[t.segments.length - 1];
                    if (lastSeg.s && lastSeg.s.length > 0) return lastSeg.s[lastSeg.s.length - 1];
                    return lastSeg.target?.id || lastSeg.target?.sta || lastSeg.target?.name;
                }
                return "unknown_end_" + (t?.no || Math.random());
            };

            // 定理 2-5：split / merge 對象一律視為平行，畫在左側
            // 優先使用 buildNode 已建好的樹節點（保留 .next 直通鏈），找不到才建最小節點
            const parallelPartners = (node.train.coupled_with || [])
                .filter(c => c.action === 'split' || c.action === 'merge')
                .map(c => {
                    const partner = findT(c.train_id);
                    if (!partner) return null;
                    const pNo = getNo(partner);
                    let nodeObj = node.merges.find(m => getNo(m.train) === pNo)
                                || node.splits.find(s => getNo(s.train) === pNo)
                                || { train: partner, next: null, splits: [], merges: [] };
                    
                    nodeObj.action = c.action; // 🌟 把 split 或 merge 的標記帶上
                    return nodeObj;
                })
                .filter(Boolean);

            let parallelGroup = [node, ...parallelPartners];

            // 🌟 核心修正 1：定義是否為合併群組 (此行保留原有的)
            const isMergeGroup = parallelGroup.some(p => p.action === 'merge');

            // merge 情境：找出所有平行成員共同匯入的後繼車 (此段保留原有的)
            const mergeNext = (() => {
                const hasMerge = (node.train.coupled_with || []).some(c => c.action === 'merge');
                if (!hasMerge) return null;
                if (node.next) return node.next;
                for (const pp of parallelPartners) { if (pp.next) return pp.next; }
                return null;
            })();

            // 🌟 核心修正 2：用 isMergeGroup 決定括弧位置，絕對不依賴 mergeNext 是否存在
            const hasLeftBracket = parallelGroup.length > 1 && !isMergeGroup;
            const hasRightBracket = parallelGroup.length > 1 && isMergeGroup;

            let gridRows = parallelGroup.map((pNode, idx) => {
                let isFirst = idx === 0;
                let isLast = idx === parallelGroup.length - 1;
                let pChipHtml = (pNode === node) ? chipHtml : _withThrough(pNode.train, mkChip(pNode.train));

                // 🌟 核心修正 3：分離左、右括弧的渲染邏輯，移除不必要的 transform
                let leftLineHtml = '';
                if (hasLeftBracket) {
                    leftLineHtml = `
                        <div style="position: relative; width: 10px; display: flex; align-items: center; align-self: stretch;">
                            <div style="width: 100%; height: 2px; background: ${lineColor};"></div>
                            <div style="position: absolute; left: 0; width: 2px; background: ${lineColor};
                                        top: ${isFirst ? 'calc(50% - 1px)' : '0'};
                                        bottom: ${isLast ? 'calc(50% - 1px)' : '0'};"></div>
                        </div>
                    `;
                }

                let rightLineHtml = '';
                if (hasRightBracket) {
                    rightLineHtml = `
                        <div style="position: relative; width: 10px; display: flex; align-items: center; align-self: stretch;">
                            <div style="width: 100%; height: 2px; background: ${lineColor};"></div>
                            <div style="position: absolute; right: 0; width: 2px; background: ${lineColor};
                                        top: ${isFirst ? 'calc(50% - 1px)' : '0'};
                                        bottom: ${isLast ? 'calc(50% - 1px)' : '0'};"></div>
                        </div>
                    `;
                }

                let futureBranches = [];
                // merge 後繼由外層統一渲染，不在各行個別顯示
                if (pNode.next && pNode.next !== mergeNext) futureBranches.push(pNode.next);
                
                if (pNode !== node && pNode.splits && pNode.splits.length > 0) {
                    let pNodeEnd = getEndSta(pNode.train);
                    pNode.splits.forEach(sNode => {
                        if (getStartSta(sNode.train) === pNodeEnd) futureBranches.push(sNode);
                    });
                }

                let extHtml = '';
                if (futureBranches.length === 1) {
                    extHtml = `
                        <div style="display:flex; align-items:center; height: 100%;">
                            <div style="width: 8px; height: 2px; background: ${lineColor}; flex-shrink: 0; margin: 0 4px;"></div>
                            ${renderNodeToHtml(futureBranches[0])}
                        </div>
                    `;
                } else if (futureBranches.length > 1) {
                    let branchesHtml = futureBranches.map((branch, bIdx) => {
                        let bFirst = bIdx === 0;
                        let bLast = bIdx === futureBranches.length - 1;
                        return `
                            <div style="display: flex; align-items: center; position: relative; padding: 2px 0;">
                                <div style="position: absolute; left: 0; width: 2px; background: ${lineColor};
                                            top: ${bFirst ? 'calc(50% - 1px)' : '0'};
                                            bottom: ${bLast ? 'calc(50% - 1px)' : '0'};"></div>
                                <div style="width: 8px; height: 2px; background: ${lineColor}; flex-shrink: 0;"></div>
                                <div style="margin-left: 4px;">
                                    ${renderNodeToHtml(branch)}
                                </div>
                            </div>
                        `;
                    }).join('');

                    extHtml = `
                        <div style="display:flex; align-items:center; height: 100%;">
                            <div style="width: 8px; height: 2px; background: ${lineColor}; flex-shrink: 0; margin-left: 4px;"></div>
                            <div style="display: flex; flex-direction: column;">
                                ${branchesHtml}
                            </div>
                        </div>
                    `;
                }

                const chipCol = hasLeftBracket ? '2' : '1';
                const rightBracketCol = hasLeftBracket ? '3' : '2';
                
                return `
                    <div style="display:contents;">
                        ${hasLeftBracket ? `<div style="grid-column: 1; align-self: stretch; display: flex;">${leftLineHtml}</div>` : ''}
                        <div style="grid-column: ${chipCol}; display:flex; align-items:center; padding: 2px 4px;">
                            ${pChipHtml}
                            ${extHtml}
                        </div>
                        ${hasRightBracket ? `<div style="grid-column: ${rightBracketCol}; align-self: stretch; display: flex;">${rightLineHtml}</div>` : ''}
                    </div>
                `;
            }).join('');

            // 🌟 核心修正 4：Grid 欄位定義也要嚴格依據 isMergeGroup
            let cols = parallelGroup.length > 1
                ? (isMergeGroup ? "max-content 10px" : "10px max-content")
                : "max-content";
                
            const gridHtml = `<div style="display: grid; grid-template-columns: ${cols}; align-items: center; gap: 0;">${gridRows}</div>`;
            
            if (mergeNext) {
                const sharedExtHtml = `<div style="display:flex; align-items:center;"><div style="width:8px; height:2px; background:${lineColor}; flex-shrink:0; margin:0 4px;"></div>${renderNodeToHtml(mergeNext)}</div>`;
                return `<div style="display:flex; align-items:center;">${gridHtml}${sharedExtHtml}</div>`;
            }
            return gridHtml;
        };

        return `<div style="display:flex; flex-direction:column; margin-bottom:12px; overflow-x:auto; padding-bottom:8px; align-items:flex-start;">${renderNodeToHtml(tree)}</div>`;
    };

        
    const familyRowHtml = _buildFamilyRow();
    // 名稱太長時換行：優先斷在「・」之後或車次之前，車次本身不拆開
    const wrapTitle = (chainNos ? `${train.type} ${chainNos}` : displayTitle).replace(/[・·•]/g, '$&<wbr>');
    const mainTitleHtml = familyRowHtml
        ? ''  // 有家族 row 時，主標題已包含在裡面
        : _withThrough(train, `<span class="train-title" style="word-break:keep-all;overflow-wrap:anywhere;font-size:clamp(20px,5vw,26px);font-weight:900;color:${trainColor};letter-spacing:1px;">${wrapTitle}</span>`);

    panel.innerHTML = `
        <div class="bottom-panel-wrapper">
            <div class="train-info-header" onclick="document.getElementById('bottom-bar').classList.toggle('expanded')">
                <div style="line-height:1.3; display:flex; flex-direction:column;">
                    ${familyRowHtml || mainTitleHtml}
                    ${(!familyRowHtml && partnerHtml) ? `<div style="display:flex;align-items:center;flex-wrap:wrap;gap:6px;margin-top:4px;">${partnerHtml}</div>` : ''}
                </div>
                <div style="font-size: clamp(13px, 3.5vw, 16px); color: ${isDarkMode ? '#E0E0E0' : '#333333'}; opacity: 0.9; margin-top: 6px; font-weight: bold;">
                    ${startStationName} <span style="margin: 0 4px; opacity: 0.7; font-size: 0.8em;">▶</span> ${endStationName}
                </div>
                <div class="mobile-drag-handle"></div>
            </div>
            
            <!-- 🌟 終極防跑位：把標題放在外面 -->
            <div class="mobile-table-header" style="width: 100%; flex-shrink: 0;">
                <div style="flex: 1.5; text-align: left; padding-left: 10px;">站名</div>
                <div style="flex: 1; text-align: center;">到站時間</div>
                <div style="flex: 1; text-align: right; padding-right: 10px;">離站時間</div>
            </div>

            <div id="bottom-scroll-container">
                ${stationsHtml}
            </div>
        </div>
    `;

    // 電腦版面板高度固定：換行後仍放不下就縮小字級（手機版可以往上展開，不必縮）
    const titleEl = panel.querySelector('.train-title');
    if (titleEl && window.innerWidth > 768) {
        const header = panel.querySelector('.train-info-header');
        let size = parseFloat(getComputedStyle(titleEl).fontSize);
        while (size > 12 && header.offsetHeight > panel.clientHeight - 10) {
            titleEl.style.fontSize = `${--size}px`;
        }
    }
}

// ==========================================
// 🚉 更新底部面板 (拓樸學終點互鎖 + 智能同向合併版)
// ==========================================
function updateBottomPanelStation(st_id) {
    const panel = document.getElementById('bottom-bar'); 
    if (!panel) return;

    let stName = getStationName(st_id);
    let currentMinutes = getCurrentSystemMinutes();

    let upboundTrains = [];
    let downboundTrains = [];
    let processedTrains = new Set();

    // 🧠 核心升級：拓樸學終點追蹤器 (Data-Driven Topology Tracker)
    const getAbsoluteDest = (tObj) => {
        let curr = tObj;
        let visited = new Set([String(curr.no || curr.train_no || curr.id)]);
        
        while (true) {
            let advanced = false;

            // 繞圈的車（山手線、大阪環状線）會一圈接一圈跑到深夜，終點只看到這一圈
            let endSeg = curr.segments && curr.segments[curr.segments.length - 1];
            if (endSeg && String(curr.segments[0].s[0]) === String(endSeg.s[endSeg.s.length - 1])) break;

            let dInfo = curr.coupled_with ? curr.coupled_with.find(cx => cx.action === "direct") : null;
            if (dInfo) {
                let nxt = timetable.find(tx => String(tx.no || tx.train_no || tx.id) === String(dInfo.train_id));
                if (nxt && !visited.has(String(nxt.no || nxt.train_no || nxt.id))) {
                    visited.add(String(nxt.no || nxt.train_no || nxt.id));
                    curr = nxt;
                    advanced = true;
                }
            }
            if (advanced) continue;

            let splitInfo = curr.coupled_with ? curr.coupled_with.find(cx => cx.action === "split" || cx.action === "merge") : null;
            if (splitInfo) {
                let partner = timetable.find(tx => String(tx.no || tx.train_no || tx.id) === String(splitInfo.train_id));
                if (partner && !visited.has(String(partner.no || partner.train_no || partner.id))) {
                    
                    if (curr.segments && curr.segments.length > 0 && partner.segments && partner.segments.length > 0) {
                        let currLastSeg = curr.segments[curr.segments.length - 1];
                        let currLastStId = String(currLastSeg.s[currLastSeg.s.length - 1]);
                        
                        let partnerStations = partner.segments.flatMap(s => s.s).map(String);
                        let pIdx = partnerStations.indexOf(currLastStId);
                        
                        if (pIdx !== -1 && pIdx < partnerStations.length - 1) {
                            visited.add(String(partner.no || partner.train_no || partner.id));
                            curr = partner; 
                            advanced = true;
                        }
                    }
                }
            }
            if (advanced) continue;
            break; 
        }
        
        if (curr && curr.segments && curr.segments.length > 0) {
            let finalSeg = curr.segments[curr.segments.length - 1];
            return getStationName(finalSeg.s[finalSeg.s.length - 1]);
        }
        return "未知";
    };

    // 1. 尋找即將發車的班次
    timetable.forEach(train => {
        if (!activeTrainTypes.has(train.type) || !train.segments) return;

        let trainNo = train.no || train.train_no || "未知";
        if (processedTrains.has(trainNo)) return;

        for (let segIdx = 0; segIdx < train.segments.length; segIdx++) {
            if (processedTrains.has(trainNo)) break; 
            let seg = train.segments[segIdx];

            for (let i = 0; i < seg.s.length; i++) {
                if (seg.s[i] === st_id && seg.v[i] !== 2 && seg.v[i] !== 3) {
                    let depT = seg.t[i * 2 + 1];
                    let absoluteNow = currentMinutes < 120 ? currentMinutes + 1440 : currentMinutes;
                    let diff = depT - absoluteNow;
                    if (diff >= 0) {
                        let isUpbound = true;
                        let foundDirection = false;

                        // 以「同段、km 不同」的鄰站判斷上下行。參考站要跳過：
                        //   ① 交會站在段邊界的重複（與本站同 id）
                        //   ② is_other 外運營商站（不在拓樸、無 km）
                        // 優先用「之後」的鄰站；若之後全是外站（如神戸三宮之後的新開地方面），
                        // 改用「之前」的鄰站反推方向。否則會退回車號奇偶亂猜（hex stopCode 尤其失準）。
                        const _tryDir = (otherId, otherIsAfter) => {
                            if (!otherId || !topology || !topology.segments) return false;
                            for (let topoSeg of topology.segments) {
                                let a = topoSeg.stations.find(s => String(s.id) === String(st_id));
                                let b = topoSeg.stations.find(s => String(s.id) === String(otherId));
                                if (a && b && a.km !== undefined && b.km !== undefined && a.km !== b.km) {
                                    // 後站 km 較小 → 上行；前站 km 較大 → 上行
                                    isUpbound = otherIsAfter ? (b.km < a.km) : (a.km < b.km);
                                    return true;
                                }
                            }
                            return false;
                        };

                        // 往後走（跨段）找第一個能定向的拓樸內鄰站
                        for (let sj = segIdx; sj < train.segments.length && !foundDirection; sj++) {
                            let sseg = train.segments[sj];
                            let startK = (sj === segIdx) ? i + 1 : 0;
                            for (let k = startK; k < sseg.s.length; k++) {
                                if (String(sseg.s[k]) === String(st_id)) continue;
                                if (_tryDir(sseg.s[k], true)) { foundDirection = true; break; }
                            }
                        }
                        // 往後找不到（之後全為外站）→ 往前走反推
                        for (let sj = segIdx; sj >= 0 && !foundDirection; sj--) {
                            let sseg = train.segments[sj];
                            let endK = (sj === segIdx) ? i - 1 : sseg.s.length - 1;
                            for (let k = endK; k >= 0; k--) {
                                if (String(sseg.s[k]) === String(st_id)) continue;
                                if (_tryDir(sseg.s[k], false)) { foundDirection = true; break; }
                            }
                        }

                        if (!foundDirection) {
                            let match = String(trainNo).match(/\d+/g);
                            if (match) {
                                let lastNum = parseInt(match[match.length - 1], 10);
                                isUpbound = (lastNum % 2 === 0);
                            } else if (train.direction !== undefined) {
                                isUpbound = (train.direction === 0 || train.direction === "0");
                            } else {
                                isUpbound = true; 
                            }
                        }

                        let destName = getAbsoluteDest(train);

                        let trainData = {
                            train: train,
                            trainNo: trainNo,
                            depTime: depT,
                            destName: destName,
                            diff: diff
                        };

                        if (isUpbound) upboundTrains.push(trainData);
                        else downboundTrains.push(trainData);

                        processedTrains.add(trainNo);

                        // 輔助：判斷某車是否在本站有實際停靠（若有，主迴圈會自行加入，不需要在這裡補）
                        const _stopsAt = (t) => t.segments && t.segments.some(seg =>
                            seg.s.some((s, vi) => String(s) === String(st_id) && seg.v[vi] !== 2)
                        );

                        // 直通前段/後段（predecessor/successor）：
                        // 僅對「バス 代行」類型生效，避免環状線直通等場合誤加不相關班次
                        const _isBusRelated = (t) => t.type === "バス" ||
                            (t.coupled_with && t.coupled_with.some(c => c.action === "direct" && timetable.some(x =>
                                String(x.no || x.train_no || x.id) === String(c.train_id) && x.type === "バス"
                            )));

                        if (train.type === "バス") {
                            // 前段（バス が発見された時：前に走った普通車を表示）
                            let firstStId = String(train.segments[0].s[0]);
                            let predTrain = timetable.find(pt => {
                                if (!pt.coupled_with || !pt.segments || pt.segments.length === 0) return false;
                                let ptLastSeg = pt.segments[pt.segments.length - 1];
                                if (String(ptLastSeg.s[ptLastSeg.s.length - 1]) !== firstStId) return false;
                                return pt.coupled_with.some(c => c.action === "direct" && String(c.train_id) === String(train.no || train.train_no));
                            });
                            if (predTrain && !_stopsAt(predTrain)) {
                                let predNo = String(predTrain.no || predTrain.train_no || predTrain.id);
                                if (activeTrainTypes.has(predTrain.type) && !processedTrains.has(predNo)) {
                                    let pDestName = getAbsoluteDest(train);
                                    let pData = { train: predTrain, trainNo: predNo, depTime: depT, destName: pDestName, diff };
                                    if (isUpbound) upboundTrains.push(pData);
                                    else downboundTrains.push(pData);
                                    processedTrains.add(predNo);
                                }
                            }
                        }

                        // 直通後段（successor）＋ split 伴侶：需要 coupled_with 存在
                        if (train.coupled_with) {
                            // 直通後段：バス 類型才加「本身不停靠本站」的後段車
                            if (train.type === "バス") {
                            let lastSeg = train.segments[train.segments.length - 1];
                            let lastStId = String(lastSeg.s[lastSeg.s.length - 1]);
                            let succInfo = train.coupled_with.find(c => c.action === "direct" && String(c.station_id) === lastStId);
                            if (succInfo) {
                                let succTrain = timetable.find(t => String(t.no || t.train_no || t.id) === String(succInfo.train_id));
                                let succNo = succTrain && String(succTrain.no || succTrain.train_no || succTrain.id);
                                if (succTrain && !_stopsAt(succTrain) && activeTrainTypes.has(succTrain.type) && !processedTrains.has(succNo)) {
                                    let sDestName = getAbsoluteDest(succTrain);
                                    let sData = { train: succTrain, trainNo: succNo, depTime: depT, destName: sDestName, diff };
                                    if (isUpbound) upboundTrains.push(sData);
                                    else downboundTrains.push(sData);
                                    processedTrains.add(succNo);
                                }
                            }
                            }

                            train.coupled_with.forEach(c => {
                                if (c.action === "split" || c.action === "merge") {
                                    let partner = timetable.find(t => String(t.no || t.train_no || t.id) === String(c.train_id));
                                    if (partner && !processedTrains.has(String(partner.no || partner.train_no || partner.id))) {
                                        
                                        let partnerHasStation = false;
                                        if (partner.segments) {
                                            for (let pSeg of partner.segments) {
                                                if (pSeg.s.map(String).includes(String(st_id))) {
                                                    partnerHasStation = true; break;
                                                }
                                            }
                                        }

                                        // 🌟 新增：地理拓樸共線判定
                                        let isSharedRoute = false;
                                        if (!partnerHasStation) {
                                            let hostStations = [];
                                            train.segments.forEach(seg => {
                                                hostStations.push(...seg.s.map(String));
                                            });
                                            
                                            // 找出當前車站與交會站(例如福島)在主車路線中的順序
                                            let currIdx = hostStations.indexOf(String(st_id));
                                            let splitIdx = hostStations.indexOf(String(c.station_id));
                                            
                                            if (currIdx !== -1 && splitIdx !== -1) {
                                                if (isUpbound) {
                                                    // 上行 (往東京)：交會站「之後」才開始共線 (例如福島之後的郡山、大宮)
                                                    isSharedRoute = (currIdx >= splitIdx);
                                                } else {
                                                    // 下行 (離開東京)：交會站「之前」才是共線 (例如東京到福島區間)
                                                    isSharedRoute = (currIdx <= splitIdx);
                                                }
                                            } else {
                                                // 防呆機制
                                                isSharedRoute = true; 
                                            }
                                        }

                                        // 只有確認在「共線區間」內，才幫伴侶車建立幽靈實體！
                                        if (!partnerHasStation && isSharedRoute) {
                                            let pDestName = getAbsoluteDest(partner);
                                            let pTrainNo = partner.no || partner.train_no || partner.id;

                                            let pTrainData = {
                                                train: partner,
                                                trainNo: String(pTrainNo),
                                                depTime: depT, 
                                                destName: pDestName,
                                                diff: diff
                                            };

                                            if (isUpbound) upboundTrains.push(pTrainData);
                                            else downboundTrains.push(pTrainData);

                                            processedTrains.add(String(pTrainNo));
                                        }
                                    }
                                }
                            });
                        }
                        break; 
                    }
                }
            }
        }
    });

    // 2. 依照發車時間排序
    upboundTrains.sort((a, b) => a.diff !== b.diff ? a.diff - b.diff : a.trainNo.localeCompare(b.trainNo));
    downboundTrains.sort((a, b) => a.diff !== b.diff ? a.diff - b.diff : a.trainNo.localeCompare(b.trainNo));

    // ==========================================
    // 🌟 終極魔法：智能同向合併 (Smart Merge + 物理併結驗證)
    // 必須符合：發車時間一樣 + 終點站一樣 + 具有實體 split 關聯
    // ==========================================
    const smartMerge = (trains) => {
        let res = [];
        let used = new Set();
        let showType = !(settings && settings.show_train_type === false);
        let showId = !(settings && settings.show_train_id === false);

        for (let i = 0; i < trains.length; i++) {
            if (used.has(i)) continue;
            let current = trains[i];
            let group = [current];

            for (let j = i + 1; j < trains.length; j++) {
                if (used.has(j)) continue;
                let other = trains[j];
                
                // 🛡️ 核心防護：檢查兩台車是否真的有「實體併結 (split)」關係
                let isPhysicallyCoupled = false;
                if (current.train.coupled_with) {
                    // 🌟 補上 merge
                    isPhysicallyCoupled = current.train.coupled_with.some(c => (c.action === "split" || c.action === "merge") && String(c.train_id) === String(other.trainNo));
                }
                if (!isPhysicallyCoupled && other.train.coupled_with) {
                    // 🌟 補上 merge
                    isPhysicallyCoupled = other.train.coupled_with.some(c => (c.action === "split" || c.action === "merge") && String(c.train_id) === String(current.trainNo));
                }
                
                // 條件嚴格：時間一致、終點一致，且「必須是物理上的併結車」才合併
                if (current.depTime === other.depTime && current.destName === other.destName && isPhysicallyCoupled) {
                    group.push(other);
                    used.add(j);
                }
            }

            if (group.length > 1) {
                let titles = group.map(g => {
                    if (showType && showId) return `${g.train.type} ${g.trainNo}`;
                    if (showType && !showId) return `${g.train.type}`;
                    if (!showType && showId) return `${g.trainNo}`;
                    return "列車";
                });
                
                res.push({
                    ...current,
                    displayTitleOverride: titles.join(" / ") // 產生合併字串
                });
            } else {
                res.push(current);
            }
        }
        return res;
    };

    upboundTrains = smartMerge(upboundTrains);
    downboundTrains = smartMerge(downboundTrains);

    // 3. UI 主題與骨架設定
    const theme = {
        cardBg: isDarkMode ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.05)',
        cardHoverBg: isDarkMode ? 'rgba(255, 255, 255, 0.15)' : 'rgba(0, 0, 0, 0.12)',
        textMain: isDarkMode ? '#FFFFFF' : '#222222',   
        textSub: isDarkMode ? '#AAAAAA' : '#666666',    
        border: isDarkMode ? '#444444' : '#DDDDDD',
        timeGray: isDarkMode ? '#BBBBBB' : '#666666' 
    };

    const buildRowHtml = (trains, dirLabel, dirColor) => {
        if (trains.length === 0) return `<div style="color: ${theme.textSub}; font-size: 13px; padding: 10px 20px; font-style: italic;">${dirLabel} 近期無班次</div>`;
        
        return trains.map(item => {
            let timeStr = formatTimeDisplay(item.depTime);
            
            let showType = !(settings && settings.show_train_type === false);
            let showId = !(settings && settings.show_train_id === false);
            
            // 1. 文字上色與開關邏輯
            const getTrainText = (trainObj, rawTrainNo) => {
                let colors = getTrainColorValue(trainObj.type);
                let tColor = colors ? (isDarkMode ? colors[0] : (colors[1] || colors[0])) : theme.textMain;
                

                let cleanTrainNo = String(rawTrainNo).split('|')[0];

                let parts = [];
                if (showType) {
                    parts.push(`<span style="color: ${tColor}; font-weight: bold; font-size: 14px;">${trainObj.type}</span>`);
                }
                if (showId) {
                    const idColor = showType ? theme.textMain : tColor;
                    const idMargin = showType ? ' margin-left: 4px;' : '';
                    parts.push(`<span style="color: ${idColor}; font-size: ${showType ? 13 : 14}px;${idMargin} font-weight: ${showType ? 'normal' : 'bold'};">${cleanTrainNo}</span>`);
                }
                
                if (parts.length === 0) {
                    return `<span style="color: ${tColor}; font-weight: bold; font-size: 14px;">列車</span>`;
                }
                
                return parts.join('');
            };

            // 2. 處理合併顯示
            let titleHtml = "";
            if (item.displayTitleOverride) {
                let group = item.train.coupled_with ? [item.train, ...item.train.coupled_with.filter(c => c.action === "split" || c.action === "merge").map(c => timetable.find(t => String(t.no || t.train_no || t.id) === String(c.train_id)))] : [item.train];
                titleHtml = group.map(g => g ? getTrainText(g, g.no || g.train_no || g.id) : "").join(`<span style="color: ${theme.textSub}; margin: 0 4px;">/</span>`);
            } else {
                titleHtml = getTrainText(item.train, item.trainNo);
            }

            return `
                <div class="station-board-item" onclick="window.triggerSelectTrain('${item.trainNo}')" style="background: ${theme.cardBg}; border-bottom: 1px solid ${theme.border}; padding: 10px 16px; cursor: pointer;">
                    <div style="display: flex; align-items: center; gap: 12px; width: 100%;">
                        
                        <div style="display: flex; flex-direction: column; align-items: flex-start; width: 55px; flex-shrink: 0;">
                            <div style="font-size: 17px; color: ${theme.textMain};">
                                ${timeStr}
                            </div>
                            <div style="color: ${theme.textSub}; font-size: 11px; margin-top: 2px;">
                                ${Math.floor(item.diff)}分
                            </div>
                        </div>
                        
                        <div style="flex: 1; display: flex; flex-direction: column; gap: 2px; min-width: 0;">
                            <div style="display: flex; align-items: baseline; flex-wrap: wrap;">
                                ${titleHtml}
                            </div>
                            <div style="font-size: 13px; color: ${theme.textMain}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                                往 ${item.destName}
                            </div>
                        </div>

                    </div>
                </div>
            `;
        }).join('');
    };

    // 4. 組裝最終介面
    panel.innerHTML = `
        <div class="bottom-panel-wrapper">
            <div class="train-info-header" onclick="document.getElementById('bottom-bar').classList.toggle('expanded')">
                <div style="width: 100%; overflow-x: auto; white-space: nowrap; scrollbar-width: none; text-align: left;">
                    <div style="font-size: clamp(20px, 5vw, 26px); font-weight: 900; color: ${theme.textMain}; letter-spacing: 1px; display: inline-block;">${stName}</div>
                </div>
                <div style="font-size: clamp(13px, 3.5vw, 16px); color: ${theme.textSub}; margin-top: 4px; font-weight: bold;">即將發車<button type="button" class="direct-map-btn" onclick="event.stopPropagation(); DirectMap.open('${st_id}')">🌳 直達圖</button><button type="button" class="direct-map-btn" onclick="event.stopPropagation(); NetworkMap.openIso('${st_id}')">⏱️ 等時圈</button></div>
                <div class="mobile-drag-handle"></div>
            </div>

            <div class="desktop-dir-col">
                <div style="color: var(--up-text); font-size: 13px; font-weight: bold; white-space: nowrap;">▲ 上行</div>
                <div style="color: var(--down-text); font-size: 13px; font-weight: bold; white-space: nowrap;">▼ 下行</div>
            </div>

            <div class="station-tab-bar" style="display: none;"> 
                <div class="station-tab active" id="tab-up" onclick="switchStationTab(0)">▲ 上行</div>
                <div class="station-tab" id="tab-down" onclick="switchStationTab(1)">▼ 下行</div>
            </div>

            <div class="mobile-table-header" style="width: 100%; flex-shrink: 0;">
                <div style="flex: 1.5; text-align: left; padding-left: 10px;">車次</div>
                <div style="flex: 1; text-align: center;">發車時間</div>
                <div style="flex: 1; text-align: right; padding-right: 10px;">目的地</div>
            </div>

            <div id="bottom-scroll-container" class="is-station">
                <div class="swipe-panel">
                    <div class="board-group" style="margin-top: 4px;">
                        ${buildRowHtml(upboundTrains, '▲ 上行', 'var(--up-badge-bg)')}
                    </div>
                </div>
                <div class="swipe-panel">
                    <div class="board-group">
                        ${buildRowHtml(downboundTrains, '▼ 下行', 'var(--down-badge-bg)')}
                    </div>
                </div>
            </div>
        </div>
    `;
}

// ==========================================
// 🌟 核心升級：通用折返路線拆解器 (Switchback Splitter)
// 專門解決前端內插法遇到「V字折返(如近鐵奈良)」會把折返點刪除的致命 Bug
// ==========================================
// topology 路線 ID → 路線（同 segments.find，ID 重複時取第一條）
function buildTopoSegIndex(topology) {
    const index = new Map();
    topology.segments.forEach(t => { if (!index.has(String(t.id))) index.set(String(t.id), t); });
    return index;
}

function splitSwitchbackSegments(trainsData, topology) {
    if (!topology || !topology.segments) return;

    // 每條線的「車站 ID → 首次出現索引」表（同 findIndex 取第一個），免得每站都線性搜尋
    const segIndex = buildTopoSegIndex(topology);
    const stationIdx = new Map();
    const stationIdxOf = (topoSeg) => {
        let m = stationIdx.get(topoSeg);
        if (!m) {
            m = new Map();
            topoSeg.stations.forEach((st, i) => { if (!m.has(String(st.id))) m.set(String(st.id), i); });
            stationIdx.set(topoSeg, m);
        }
        return m;
    };

    trainsData.forEach(train => {
        if (!train.segments) return;
        let newSegments = [];

        train.segments.forEach(seg => {
            let topoSeg = segIndex.get(String(seg.id));
            // 如果找不到實體路線，或停靠站少於 3 個(不可能折返)，直接放行
            if (!topoSeg || seg.s.length < 3) {
                newSegments.push(seg);
                return;
            }

            // 1. 查出這條線所有停靠站在 topology 中的「絕對索引值」
            const idxMap = stationIdxOf(topoSeg);
            let indices = seg.s.map(st_id => idxMap.get(String(st_id)) ?? -1);

            let splitPoints = [];
            let currentDir = null; // 1 代表數值遞增(往東/南)，-1 代表遞減(往西/北)

            // 2. 掃描陣列，偵測「行駛方向」是否發生逆轉！
            for (let i = 0; i < indices.length - 1; i++) {
                let idx1 = indices[i];
                let idx2 = indices[i+1];
                if (idx1 === -1 || idx2 === -1) continue;

                let dir = idx2 > idx1 ? 1 : (idx2 < idx1 ? -1 : 0);
                if (dir !== 0) {
                    if (currentDir === null) {
                        currentDir = dir;
                    } else if (currentDir !== dir) {
                        // 💥 抓到了！方向逆轉了！把這個轉折點記下來！
                        splitPoints.push(i);
                        currentDir = dir;
                    }
                }
            }

            // 3. 根據轉折點，把這段路線狠狠劈成兩半 (或多半)
            if (splitPoints.length === 0) {
                newSegments.push(seg);
            } else {
                let startIndex = 0;
                for (let sp of splitPoints) {
                    newSegments.push({
                        id: seg.id,
                        s: seg.s.slice(startIndex, sp + 1),
                        t: seg.t.slice(startIndex * 2, (sp + 1) * 2),
                        v: seg.v.slice(startIndex, sp + 1)
                    });
                    startIndex = sp;
                }
                // 把最後剩下的尾巴也推入
                newSegments.push({
                    id: seg.id,
                    s: seg.s.slice(startIndex),
                    t: seg.t.slice(startIndex * 2),
                    v: seg.v.slice(startIndex)
                });
            }
        });
        
        // 用拆解完的安全路段覆蓋原本的資料
        train.segments = newSegments;
    });
}

// ==========================================
// 🌟 核心升級：時刻表自動補點 (空間線性內插法)
// 解決快車未紀錄通過站，導致畫布支線(如內灣線)斷線的問題
// ==========================================
function interpolatePassingStations(timetable, topology) {
    if (!topology || !topology.segments) return;

    // 每個 segment 的「相鄰站對」集合：資料若已由轉換階段補齊通過站
    // （tools/interpolate_passes.py），這裡就不該再動它——下方以 findIndex 取起訖站的
    // 走法在環狀線（起站同時在段頭段尾，如山手線 東京 @0/@34.5）會走反方向。
    const adjCache = new Map();
    const adjOf = (topoSeg) => {
        let adj = adjCache.get(topoSeg);
        if (!adj) {
            adj = new Set();
            const st = topoSeg.stations;
            for (let i = 0; i + 1 < st.length; i++) {
                adj.add(st[i].id + '|' + st[i + 1].id);
                adj.add(st[i + 1].id + '|' + st[i].id);
            }
            adjCache.set(topoSeg, adj);
        }
        return adj;
    };

    const segIndex = buildTopoSegIndex(topology);

    timetable.forEach(train => {
        if (!train.segments) return;

        train.segments.forEach(seg => {
            // 1. 找出這條線在 topology 裡的實體鐵軌資料
            let topoSeg = segIndex.get(String(seg.id));
            if (!topoSeg || !topoSeg.stations) return;

            // 已完整（每對相鄰停靠在拓樸上都相鄰）→ 不需補站
            const adj = adjOf(topoSeg);
            let complete = true;
            for (let i = 0; i + 1 < seg.s.length; i++) {
                if (seg.s[i] !== seg.s[i + 1] && !adj.has(seg.s[i] + '|' + seg.s[i + 1])) { complete = false; break; }
            }
            if (complete) return;

            let new_s = [];
            let new_t = [];
            let new_v = [];

            // 2. 確定這班車在這段實體線的起點與終點
            let startIdx = topoSeg.stations.findIndex(st => String(st.id) === String(seg.s[0]));
            let endIdx = topoSeg.stations.findIndex(st => String(st.id) === String(seg.s[seg.s.length - 1]));

            if (startIdx === -1 || endIdx === -1) return; // 防呆機制

            let step = startIdx <= endIdx ? 1 : -1;
            let lastKnownIdx = 0; // 紀錄「上一個有在時刻表裡的站」

            // 3. 順著實體鐵軌一路往下走，檢查每個車站
            for (let i = startIdx; startIdx <= endIdx ? i <= endIdx : i >= endIdx; i += step) {
                let currentTopoSt = topoSeg.stations[i];
                let originalIdx = seg.s.findIndex(id => String(id) === String(currentTopoSt.id));

                if (originalIdx !== -1) {
                    // 👉 狀況 A：這個站原本就在時刻表裡 (有停靠、或原本就有抓到的通過站)
                    new_s.push(seg.s[originalIdx]);
                    new_t.push(seg.t[originalIdx * 2], seg.t[originalIdx * 2 + 1]);
                    new_v.push(seg.v[originalIdx]);
                    lastKnownIdx = originalIdx; // 更新進度
                } else {
                    // 👉 狀況 B：抓到漏網之魚！(例如北新竹)
                    let nextKnownIdx = lastKnownIdx + 1;

                    // 確保後面還有站可以對照
                    if (nextKnownIdx < seg.s.length) {
                        let prevStId = seg.s[lastKnownIdx];
                        let nextStId = seg.s[nextKnownIdx];

                        let prevTopoSt = topoSeg.stations.find(st => String(st.id) === String(prevStId));
                        let nextTopoSt = topoSeg.stations.find(st => String(st.id) === String(nextStId));

                        // 必須要有里程數才能計算比例
                        if (prevTopoSt && nextTopoSt && currentTopoSt.km !== undefined) {
                            let t1 = seg.t[lastKnownIdx * 2 + 1]; // 上一站離站時間
                            let t2 = seg.t[nextKnownIdx * 2];     // 下一站到站時間

                            // 處理跨夜邏輯 (例如 23:50 到 00:10)
                            if (t2 < t1) t2 += 1440;

                            // 🧮 依「里程比例」計算通過時間
                            let totalDist = Math.abs(nextTopoSt.km - prevTopoSt.km);
                            let currentDist = Math.abs(currentTopoSt.km - prevTopoSt.km);

                            let passTime = t1;
                            if (totalDist > 0) {
                                passTime = t1 + (t2 - t1) * (currentDist / totalDist);
                            }

                            // 將算出來的通過站偷偷塞進去
                            new_s.push(currentTopoSt.id);
                            new_t.push(passTime, passTime); // 通過站的到離時間一樣
                            new_v.push(2); // 2 代表「通過」
                        }
                    }
                }
            }

            // 4. 用補滿的資料覆蓋掉原本有破洞的資料
            seg.s = new_s;
            seg.t = new_t;
            seg.v = new_v;
        });
    });
}

// ==========================================
// 🌟 完美縫合器 (修復跨夜時光倒流 Bug)
// ==========================================
function stitchTrainSegments(trainsData, topology) {
    // 下一段的開頭比上一段的結尾早：差很多是跨過午夜；只差幾分鐘是交界站在兩段記的到、發時刻不同，視為同時
    const nextTime = (tA, tB) => tB >= tA ? tB : (tA - tB > 300 ? tB + 1440 : tA);

    if (!topology || !topology.segments) return;

    const getStationKm = (stId, lineId) => {
        let seg = topology.segments.find(s => String(s.id) === String(lineId));
        if (seg) {
            let st = seg.stations.find(s => String(s.id) === String(stId));
            if (st && st.km !== undefined) return st.km;
        }
        return null;
    };

    trainsData.forEach(train => {
        if (!train.segments || train.segments.length < 2) return;

        sortTrainSegments(train);

        for (let i = 0; i < train.segments.length - 1; i++) {
            let segA = train.segments[i];
            let segB = train.segments[i + 1];
            
            // ... (下面這段維持原本你貼入的邏輯不變) ...
            let lastStA = segA.s[segA.s.length - 1];
            let firstStB = segB.s[0];

            if (String(lastStA) !== String(firstStB)) {
                let junc = getJunction(lastStA, firstStB, segA.id, segB.id);
                // 👉 狀況 A：正常的直接交會
                if (junc && junc.type === 'direct') {
                    let juncId = junc.id;
                    let tA = segA.t[segA.t.length - 1]; 
                    let tB = segB.t[0];                 

                    let kmA = getStationKm(lastStA, segA.id);
                    let kmJ_A = getStationKm(juncId, segA.id);
                    let kmJ_B = getStationKm(juncId, segB.id);
                    let kmB = getStationKm(firstStB, segB.id);

                    if (kmA !== null && kmJ_A !== null && kmJ_B !== null && kmB !== null) {
                        let distA_J = Math.abs(kmJ_A - kmA);
                        let distJ_B = Math.abs(kmB - kmJ_B);
                        let totalDist = distA_J + distJ_B;

                        let passTime = tA;
                        if (totalDist > 0) {
                            let tB_adj = nextTime(tA, tB); 
                            passTime = tA + (tB_adj - tA) * (distA_J / totalDist);
                            if (passTime >= 1440) passTime -= 1440;
                        }

                        // 防呆：避免塞入重複的站點
                        if (lastStA !== juncId) {
                            segA.s.push(juncId);
                            segA.t.push(passTime, passTime);
                            segA.v.push(2); 
                        }
                        if (firstStB !== juncId) {
                            segB.s.unshift(juncId);
                            segB.t.unshift(passTime, passTime);
                            segB.v.unshift(2); 
                        }
                    }
                } 
                // 👉 狀況 B：無中生有造橋！(解決名古屋線直通難波線的問題)
                else if (junc && junc.type === 'bridge') {
                    let junc1 = junc.junc1; // 伊勢中川
                    let junc2 = junc.junc2; // 鶴橋

                    let tA = segA.t[segA.t.length - 1];
                    let tB = segB.t[0];

                    let kmA = getStationKm(lastStA, segA.id);
                    let kmJ1_A = getStationKm(junc1, segA.id);
                    let kmJ1_Bridge = getStationKm(junc1, junc.line);
                    let kmJ2_Bridge = getStationKm(junc2, junc.line);
                    let kmJ2_B = getStationKm(junc2, segB.id);
                    let kmB = getStationKm(firstStB, segB.id);

                    if (kmA !== null && kmJ1_A !== null && kmJ1_Bridge !== null && kmJ2_Bridge !== null && kmJ2_B !== null && kmB !== null) {
                        let dist1 = Math.abs(kmJ1_A - kmA);
                        let distBridge = Math.abs(kmJ2_Bridge - kmJ1_Bridge);
                        let dist2 = Math.abs(kmB - kmJ2_B);
                        let totalDist = dist1 + distBridge + dist2;

                        if (totalDist > 0) {
                            let tB_adj = nextTime(tA, tB);
                            let tJunc1 = tA + (tB_adj - tA) * (dist1 / totalDist);
                            let tJunc2 = tA + (tB_adj - tA) * ((dist1 + distBridge) / totalDist);

                            if (tJunc1 >= 1440) tJunc1 -= 1440;
                            if (tJunc2 >= 1440) tJunc2 -= 1440;

                            // 1. 補齊上一段
                            if (lastStA !== junc1) {
                                segA.s.push(junc1);
                                segA.t.push(tJunc1, tJunc1);
                                segA.v.push(2);
                            }

                            // 2. 創造橋接段 (大阪線: 伊勢中川 -> 鶴橋)
                            let newSeg = {
                                id: junc.line,
                                s: [junc1, junc2],
                                t: [tJunc1, tJunc1, tJunc2, tJunc2],
                                v: [2, 2]
                            };

                            // 3. 補齊下一段 (如果下一段已經是鶴橋開頭，就不重複塞)
                            if (firstStB !== junc2) {
                                segB.s.unshift(junc2);
                                segB.t.unshift(tJunc2, tJunc2);
                                segB.v.unshift(2);
                            }

                            train.segments.splice(i + 1, 0, newSeg);
                            i++; // 跳過剛造好的橋，避免無限迴圈
                        }
                    }
                }
            }
        }
    });
}

window.triggerSelectTrain = function(trainNo, saveHistory = true, preventCameraJump = false) {
    let targetTrain = timetable.find(t => (t.no === trainNo || t.train_no === trainNo));

    if (targetTrain) {
        let historyData = window.buildTrainHistoryData(targetTrain);
        window.updateSearchInputText(historyData.keyword);
        if (saveHistory) {
            SearchHistoryManager.add({ type: 'train', id: historyData.id, keyword: historyData.keyword, displayHtml: historyData.displayHtml });
        }

        let originStationId = selectedStation;

        selectedTrain = targetTrain;
        selectedStation = null;
        
        // ==========================================
        // 🌟 新增：只有在點擊時，才執行一次龐大的 BFS 家族擴散運算！
        // ==========================================
        cachedStationChainSet = null; // 清空車站快取
        cachedPartnerIds = new Set();
        let pQueue = [selectedTrain];
        const chainNos = new Set([String(selectedTrain.no || selectedTrain.train_no || selectedTrain.id)]);

        const _isCircularTrain = (t) => {
            if (!t.segments || t.segments.length === 0) return false;
            return String(t.segments[0].s[0]) === String(t.segments[t.segments.length - 1].s[t.segments[t.segments.length - 1].s.length - 1]);
        };

        // ==========================================
        // 🌟 更新：光速 O(1) 家族擴散 (完美支援雙向指標)
        // ==========================================
        while (pQueue.length > 0) {
            let curr = pQueue.shift();
            let currNo = String(curr.no || curr.train_no || curr.id);
            const isChainMember = chainNos.has(currNo);

            if (curr.coupled_with) {
                curr.coupled_with.forEach(c => {
                    let pId = String(c.train_id);
                    if (cachedPartnerIds.has(pId)) return;
                    
                    // 🌟 嚴格配對：今天找今天，昨天找昨天，絕對不會找錯車！
                    let pTrain = timetable.find(t => 
                        String(t.no || t.train_no || t.id) === pId && 
                        (t._isYesterday === curr._isYesterday) 
                    );

                    if (!pTrain || pTrain === selectedTrain) return;

                    if (c.action === "split" || c.action === "merge") {
                        cachedPartnerIds.add(pId);
                        pQueue.push(pTrain);
                    } else if (c.action === "direct") {
                        if (_isCircularTrain(curr) || _isCircularTrain(pTrain)) return;
                        if (isChainMember) chainNos.add(pId);
                        cachedPartnerIds.add(pId);
                        pQueue.push(pTrain);
                    } else if (c.action === "direct_from") { // 🌟 新增：立刻讀取剛剛建好的反向直通指標
                        if (_isCircularTrain(curr) || _isCircularTrain(pTrain)) return;
                        cachedPartnerIds.add(pId);
                        pQueue.push(pTrain);
                    }
                });
            }
        }

        updateBottomPanel(selectedTrain);

        // ... (後面維持你原本尋找 targetMinutes 的邏輯)

        // 🌟 3. 查出這班車在剛剛那個車站的「準確時間」
        let targetMinutes = null;
        if (originStationId && targetTrain.segments) {
            for (let seg of targetTrain.segments) {
                for (let i = 0; i < seg.s.length; i++) {
                    if (String(seg.s[i]) === String(originStationId)) {
                        let arrTime = seg.t[i * 2];
                        let depTime = seg.t[i * 2 + 1];
                        
                        // 雙重保險抓取時間
                        if (arrTime !== null && arrTime !== undefined && arrTime !== "" && !isNaN(arrTime) && arrTime >= 0) {
                            targetMinutes = Number(arrTime);
                        } else if (depTime !== null && depTime !== undefined && depTime !== "" && !isNaN(depTime) && depTime >= 0) {
                            targetMinutes = Number(depTime);
                        }
                        break;
                    }
                }
                if (targetMinutes !== null) break;
            }
        }

        // 🌟 4. 呼叫超級大腦進行精準雙軸降落！
        if (preventCameraJump) {
            // 如果是點擊畫布或面板切換，不要移動鏡頭，原地重繪就好！
            if (typeof redrawAll === 'function') redrawAll();
        } else if (originStationId && targetMinutes !== null) {
            // 如果我們知道你是從哪個車站點的，就精準降落在那個「交會點」
            let stName = getStationName(originStationId);
            focusStationOnCanvas(originStationId, stName, targetMinutes);
        } 
        // 🌟 5. 保底機制：如果找不到交會點，就直接飛到這班車的「發車起站」！
        else if (targetTrain.segments && targetTrain.segments.length > 0) {
            let firstSeg = targetTrain.segments[0];
            let firstStationId = firstSeg.s[0];
            let stName = getStationName(firstStationId);
            let firstTime = firstSeg.t[0] !== null ? firstSeg.t[0] : firstSeg.t[1];
            
            if (firstTime !== null && firstTime !== undefined) {
                focusStationOnCanvas(firstStationId, stName, Number(firstTime));
            } else {
                redrawAll();
            }
        } else {
            redrawAll();
        }
    }
};

// ==========================================
// 🔄 跨系統無縫切換器 (防呆與路徑檢查版)
// ==========================================
window.switchToSystem = async function(systemPath) {
    // 1. 喚醒 Loading
    const loader = document.getElementById('loading-overlay');
    loader.classList.remove('hidden');

    try {
        // 2. 核心邏輯：從 global.json 檢查該路徑對應的系統是否為 active
        const res = await fetch('data/global.json', { cache: 'no-cache' });
        const globalData = await res.json();
        
        // 將系統清單攤平為一個陣列，方便查找（相容扁平 systems 與分組 groups）
        const allSystems = globalData.countries.flatMap(flattenSystems);
        
        // 檢查目標路徑是否存在，且 is_active 為 true
        const target = allSystems.find(s => systemPath.includes(s.id));
        
        if (!target || !target.is_active) {
            alert("🚧 該路線的運行圖尚未建置完成，敬請期待！");
            loader.classList.add('hidden');
            return;
        }

        // 3. 檢查通過，繼續原本的流程
        const basePath = window.location.hostname === 'localhost' ? '' : '/TRA_Visualization';
        const fullPath = `${basePath}/${systemPath}`;

        const checkRes = await fetch(`${fullPath}json/setting.json`, { cache: 'no-cache' });
        if (!checkRes.ok) throw new Error("File not found");
        
        init(fullPath); 
    } catch (e) {
        loader.classList.add('hidden');
        alert("🚧 系統切換失敗，請確認該系統資料已部署至伺服器。");
        console.error("Switch failed:", e);
    }
};

// ==========================================
// 🔄 跨面板互動觸發器 (終極驗屍官追蹤版)
// ==========================================
window.triggerSelectStation = function(st_id) {
    selectedStation = st_id;
    updateBottomPanelStation(selectedStation); 
    let stName = getStationName(st_id);
    window.updateSearchInputText(stName); 
    
    // 🌟 寫入歷史紀錄
    SearchHistoryManager.add({ type: 'station', id: st_id, keyword: stName, displayHtml: `<span class="search-item-badge badge-station">車站</span> <span style="margin-left: 8px;">${stName}</span>` });

    let targetMinutes = null;

    if (selectedTrain && selectedTrain.segments) {
        for (let seg of selectedTrain.segments) {
            for (let i = 0; i < seg.s.length; i++) {
                if (String(seg.s[i]) === String(st_id)) {
                    let arrTime = seg.t[i * 2];
                    let depTime = seg.t[i * 2 + 1];
                    
                    
                    if (arrTime !== null && arrTime !== undefined && arrTime !== "" && !isNaN(arrTime) && arrTime >= 0) {
                        targetMinutes = Number(arrTime);
                    } else if (depTime !== null && depTime !== undefined && depTime !== "" && !isNaN(depTime) && depTime >= 0) {
                        targetMinutes = Number(depTime);
                    }
                    break;
                }
            }
            if (targetMinutes !== null) break;
        }
    }

    focusStationOnCanvas(st_id, stName, targetMinutes);
};

async function loadTimetableData(dateOrType, { redraw = true } = {}) {
    try {
        // 組合系統（settings.compose）逐一抓各成員再合併；一般系統直接抓自己的檔
        const day = settings.compose
            ? await fetchComposedDay(dateOrType)
            : await fetchSystemDay(currentSystemPath, settings, dateOrType);
        let todayData = day.today;

        // ... (執行拆解、縫合與時間優化)
        splitSwitchbackSegments(todayData, topology);
        stitchTrainSegments(todayData, topology);
        optimizeTrainTimesForDisplay(todayData);
        interpolatePassingStations(todayData, topology);

        // ------------------------------------------
        // 2. 「昨天」的時刻表 (捕捉跨夜車殘影)
        // ------------------------------------------
        let yesterdayData = [];
        try {
            let rawYesterday = day.yest;
            if (rawYesterday) {

                // 先粗篩出「可能跨夜」的車再做縫合/內插：日間車（時間都在 4:00～23:00 且不倒流）
                // 不可能被推到 1440 之後，整份處理完再丟掉只是白白耗掉數百毫秒。
                rawYesterday = rawYesterday.filter(mayCrossMidnight);

                // ... (保留你原本後續 rawYesterday 的縫合、推移 -1440 邏輯) ...
                stitchTrainSegments(rawYesterday, topology);
                optimizeTrainTimesForDisplay(rawYesterday);
                interpolatePassingStations(rawYesterday, topology);

                // 開始篩選並平移昨天的跨夜車
                rawYesterday.forEach(train => {
                    let hasCrossNight = false;
                    
                    // 為了不污染原始資料，做深拷貝
                    let shiftedTrain = JSON.parse(JSON.stringify(train));
                    shiftedTrain._isYesterday = true; // 做個記號，代表這是殘影車

                    // 殘影車與今天的同號車是不同的實體班次：主鍵加 "|y"（顯示端一律取 '|' 之前，
                    // 畫面不受影響），配對對象也對應到昨天的版本。否則 find-by-no 會抓到今天那班，
                    // 例如昨天 0:30 抵達東京、直通的車被接到今天 24:35 發車的同號車 → 畫出橫跨整天的接駁線。
                    if (shiftedTrain.no !== undefined) shiftedTrain.no = `${shiftedTrain.no}|y`;
                    if (shiftedTrain.train_no !== undefined) shiftedTrain.train_no = `${shiftedTrain.train_no}|y`;
                    if (Array.isArray(shiftedTrain.coupled_with)) {
                        shiftedTrain.coupled_with.forEach(c => { c.train_id = `${c.train_id}|y`; });
                    }
                    
                    shiftedTrain.segments.forEach(seg => {
                        // 如果這條線有 >= 1440 的時間，代表它有跨到「今天」
                        if (seg.t.some(time => time >= 1440)) {
                            hasCrossNight = true;
                        }
                        // 🌟 核心魔法：將所有時間往前推一天 (-24小時)
                        seg.t = seg.t.map(time => time - 1440);
                    });

                    // 只有真正跨越午夜的車，才獲准加入今天的畫布
                    if (hasCrossNight) {
                        yesterdayData.push(shiftedTrain);
                    }
                });
            }
        } catch (e) {
            }

        // ------------------------------------------
        // 3. 雙劍合璧：將今天與昨天的跨夜殘影合併
        // ------------------------------------------
        timetable = todayData.concat(yesterdayData);
        currentDate = dateOrType; 

        buildBidirectionalCoupling(timetable);

        // 🌟 啟動權重計算機！根據這份剛合併好的班表，統計出今天的大站
        calculateStationWeights();

        // 大掃除
        selectedTrain = null;
        selectedStation = null;
        hoveredTrain = null;
        hoveredStation = null;
        updateBottomPanel(null);

        // 🌟 破案關鍵：切換平假日後，必須重新掃描新班表，生出專屬的車種按鈕！
        const typesBefore = [...activeTrainTypes];      // buildUI 會把車種全部勾回來
        buildUI();
        updateTrainTypeVisibility();

        // 重新繪製新的一天的畫布（初次載入由 init 定位鏡頭後再畫）
        if (redraw) {
            TouristTrains.dateChanged(typesBefore);
            redrawAll();
        }

    } catch (e) {
        alert(typeof DecompressionStream === 'undefined'
            ? '瀏覽器版本太舊，無法讀取時刻表。\n請更新到 Chrome 80、Safari（iOS）16.4、Firefox 113 以上。'
            : `無法載入時刻表 (${dateOrType})！\n可能是資料尚未爬取。`);
        console.error(e);
    }
}

// 攤平一個國家的所有系統（相容扁平 country.systems 與分組 country.groups）
function flattenSystems(country) {
    if (Array.isArray(country.systems)) return country.systems;
    if (Array.isArray(country.groups)) return country.groups.flatMap(g => g.systems || []);
    return [];
}

// 從首頁（或全國路網圖）進入某個系統的運行圖
// given：不讀 setting.json、直接用這份設定（全國路網圖選線臨時產生的組合）
// date：直接開在這一天（上一頁／下一頁回到之前看的日期）
function enterSystem(path, given = null, date = null) {
    const loader = document.getElementById('loading-overlay');
    if (loader) {
        loader.style.display = 'flex';
        loader.classList.remove('hidden');
    }
    document.getElementById('landing-page').style.display = 'none';
    document.getElementById('app').style.display = 'flex';
    return init(path, given, date);
}

// ==========================================
// 🌟 產生首頁系統選單
// ==========================================
// 一個國家一張卡片。country.groups（選用）：依地區分組，一次只列出一個地區的系統
function makeCountryCard(country) {
    const make = (tag, className, text = '') => {
        const el = document.createElement(tag);
        el.className = className;
        el.textContent = text;
        return el;
    };
    const makeBtn = (text, onclick, className = '') => {
        const btn = make('button', `pill-btn ${className}`, text);
        btn.onclick = onclick;
        return btn;
    };
    // country.id 決定資料路徑；分組僅為顯示用，不影響路徑
    const makeSystemBtn = (sys) => {
        if (sys.is_active) return makeBtn(sys.chinese_name, () => enterSystem(`data/${country.id}/${sys.id}/`));
        const btn = makeBtn(`${sys.chinese_name} (建置中)`, null);
        btn.disabled = true;
        return btn;
    };

    const card = make('section', 'home-card');
    card.appendChild(make('h2', '', country.chinese_name));

    const rows = country.groups ? card : card.appendChild(make('div', 'home-rows'));

    // country.network（選用）：跨系統的全國路網圖（tools/build_network.py 產生）
    if (country.network) {
        const row = make('div', 'home-row');
        row.append(
            makeBtn(`🗺️ ${country.network.name}`, () => NetworkMap.openNetwork(country), 'network-entry-btn'),
            makeBtn(`🔁 ${country.network.scope}轉乘查詢`, () => TransferUI.openNation(country), 'network-entry-btn'));
        rows.appendChild(row);
        networkCountries.push(country);
    }

    const systems = make('div', 'home-row home-systems');
    if (!country.groups) {
        // network_only（選用）：只出現在全國路網圖與查詢的系統（班次全是預估的）
        systems.append(...country.systems.filter(s => !s.network_only).map(makeSystemBtn));
        rows.appendChild(systems);
        return card;
    }

    card.classList.add('wide');
    const storageKey = `home_group_${country.id}`;   // 記住上次看的地區
    const tabs = make('div', 'home-row home-groups');
    const show = (group) => {
        country.groups.forEach((g, i) => tabs.children[i].setAttribute('aria-pressed', g === group));
        systems.classList.toggle('tourist', !!group.tourist);
        if (group.tourist) TouristTrains.fill(systems, group, country);
        else systems.replaceChildren(...group.systems.map(makeSystemBtn));
    };
    country.groups.forEach(group => {
        const tab = make('button', 'home-group', group.chinese_name);
        if (group.systems) tab.appendChild(make('span', 'count', group.systems.length));
        tab.onclick = () => {
            show(group);
            try { localStorage.setItem(storageKey, group.id); } catch { /* 瀏覽器不給存就算了 */ }
        };
        tabs.appendChild(tab);
    });
    let last = null;
    try { last = localStorage.getItem(storageKey); } catch { /* 同上 */ }
    show(country.groups.find(g => g.id === last) || country.groups[0]);
    card.append(tabs, systems);
    return card;
}

// ==========================================
// 🚂 首頁的觀光列車分頁（global.json 分組的 tourist）
//   清單由 tools/build_tourist.py 產生。點一種列車：開在下一個行駛日，路線只含它走的區間（已在工具裡排好）、車種只勾它
// ==========================================
const TouristTrains = (() => {
    const DAY = 86400000;
    const files = new Map();       // 網址 → 內容（Promise）
    const get = (url) => {
        if (!files.has(url)) files.set(url, fetch(url, { cache: 'no-cache' }).then(res => {
            if (!res.ok) throw new Error(`${url} ${res.status}`);
            return res.json();
        }).catch(e => { files.delete(url); throw e; }));
        return files.get(url);
    };
    const isoDay = (ms) => new Date(ms).toISOString().slice(0, 10);

    // 那天有沒有開。規則與 core.js 的 dayFilter 一致
    function runs({ days }, holidays, date) {
        if (days.dates?.includes(date)) return true;
        const off = days[holidays.has(date) || [0, 6].includes(new Date(date).getUTCDay()) ? 'holiday' : 'weekday'];
        return !!off && !off.includes(date);
    }
    // 從 date 起（含）往後（step = 1）或往前（-1）最近的行駛日
    function nearest(item, holidays, date, step) {
        const start = Date.parse(date);
        for (let i = 0; i < 400; i++) {
            const day = isoDay(start + i * step * DAY);
            if (runs(item, holidays, day)) return day;
        }
        return null;
    }
    // 今天起最近的行駛日；已公布的都過了就取最後一天
    function nextRun(item, holidays, today) {
        const date = nearest(item, holidays, today, 1);
        return date ? { date, past: false } : { date: item.days.dates[item.days.dates.length - 1], past: true };
    }

    function dayText(date, today) {
        const [y, m, d] = date.split('-').map(Number);
        return `${y === Number(today.slice(0, 4)) ? '' : `${y}/`}${m}/${d}（${'日一二三四五六'[new Date(date).getUTCDay()]}）`;
    }
    function dayLabel({ date, past }, today) {
        if (date === today) return '今天行駛';
        return past ? `已結束，最後 ${dayText(date, today)}` : `下次 ${dayText(date, today)}`;
    }

    async function fill(box, group, country) {
        const mine = box._tourist = {};      // 載入途中又切到別的分頁就不填
        const still = () => box._tourist === mine && box.classList.contains('tourist');
        box.replaceChildren('載入中…');
        try {
            const [index, network] = await Promise.all([get(group.tourist), get(country.network.path)]);
            const calendars = new Map(await Promise.all([...new Set(index.groups.flatMap(g => g.trains.map(t => t.calendar)))]
                .map(async url => [url, new Set(url ? await get(url) : [])])));
            if (!still()) return;
            const today = isoDay(Date.now() + network.timezone_offset * 3600000);
            box.replaceChildren(...index.groups.flatMap(g => {
                const head = document.createElement('h3');
                head.textContent = g.name;
                return [head, ...g.trains.map(item => {
                    const run = nextRun(item, calendars.get(item.calendar), today);
                    const btn = document.createElement('button');
                    btn.className = 'tourist-btn';
                    btn.classList.toggle('past', run.past);
                    if (item.color) {
                        btn.style.setProperty('--dark', item.color[0]);
                        btn.style.setProperty('--light', item.color[1]);
                    }
                    if (item.image) {
                        const img = document.createElement('img');
                        Object.assign(img, { loading: 'lazy', alt: '', width: 640, height: 360, src: item.image, onerror: () => img.remove() });
                        btn.append(img);
                    }
                    const line = (tag, text) => { const el = document.createElement(tag); el.textContent = text; btn.append(el); };
                    line('b', item.name);
                    line('span', item.route);
                    line('small', dayLabel(run, today) + (item.tour_only ? '・整團行程' : ''));
                    btn.onclick = () => open(item, run.date, country, network, calendars.get(item.calendar));
                    return btn;
                })];
            }));
        } catch (e) {
            console.error('無法載入觀光列車清單', e);
            if (still()) box.replaceChildren('無法載入觀光列車清單，請檢查網路後再試一次');
        }
    }

    async function open(item, date, country, network, holidays) {
        let given = null;
        if (item.compose) {      // 跨公司：臨時組合成一個系統，同全國路網圖選線
            given = {
                system_id: 'custom_path', system_name: item.name, network_country: country, start_date: date,
                data_fetch_strategy: 'WEEKEND_FILE', calendar_type: 'WEEKDAY_BITMAP', holiday_calendar: network.holiday_calendar,
                prefix_ids: true, compose: item.compose, compose_main: item.path, station_links: item.station_links,
            };
            NetworkMap.setCountry(country);
        }
        const path = given ? `data/${country.id}/` : item.path;
        await enterSystem(path, given, date);
        if (currentSystemPath !== path || (given && settings !== given)) return;     // 載入途中又開了別的系統
        show(item, holidays, date, true);
    }

    // 那天的路線，index 用來比對有沒有換。切片有 train 的（各條行車路徑分開排）只留當天有車的那幾條
    function routeOf(item, date, trains) {
        if (!item.lines) return { index: item.by_day[date], route: item.routes[item.by_day[date]] };
        const nos = new Set(trains.flatMap(t => t._nos || [String(t.no)])), strips = [];
        for (const l of item.lines) {
            if (!strips.length || l.gap) strips.push([]);
            strips[strips.length - 1].push(l);
        }
        const used = strips.map(s => s.some(l => !l.train || l.train.some(no => nos.has(no))));
        const route = strips.filter((_, i) => used[i]).flat();
        if (!route.length) return { index: 'all', route: item.lines };
        return { index: used.join(), route: [{ ...route[0], gap: 0 }, ...route.slice(1)] };
    }

    // 畫出那天走的路線。only：車種只勾這種列車，並縮放到整段行程
    function show(item, holidays, date, only) {
        const trains = timetable.filter(t => !t._isYesterday && item.types.includes(t.type));
        if (!trains.length) return;
        if (only) checkTypes(trains.map(t => t.type));
        const { index, route } = routeOf(item, date, trains), old = settings.view_presets[CUSTOM_VIEW_KEY];
        const moved = old?.tourist?.item !== item || old.tourist.index !== index;      // 每天路線都一樣的車換日期時不必重設
        if (moved) {
            const lines = route.map(sl => ({ ...sl, fixed: true }));
            settings.view_presets[CUSTOM_VIEW_KEY] = { name: `🚂 ${item.name}`, lines, view_type: 'LINEAR', button_color: ['#FFB300', '#F57F17'], tourist: { item, holidays, index } };
            buildRouteSelector();
            handleRouteSwitch(CUSTOM_VIEW_KEY, true);
        }
        if (!moved && !only) return;
        const times = trains.flatMap(t => t.segments.flatMap(s => s.is_other ? [] : s.t)).filter(x => x !== null);
        fitToSpan(times.reduce((a, b) => Math.min(a, b)), times.reduce((a, b) => Math.max(a, b)));
    }

    function checkTypes(types) {
        activeTrainTypes = new Set(types);
        document.querySelectorAll('#train-type-container .pill-btn').forEach(b => { if (b._updateStyle) b._updateStyle(); });
        (window._allGroupUpdateFns || []).forEach(fn => fn());
    }

    // 在圖上改日期後（loadTimetableData）：還在看這種列車時，路線換成那天走的。before：改日期前勾選的車種
    function dateChanged(before) {
        const now = currentRouteView === CUSTOM_VIEW_KEY && settings?.view_presets?.[CUSTOM_VIEW_KEY]?.tourist;
        if (!now) return;
        const { item, holidays } = now, only = before.length > 0 && before.every(t => item.types.includes(t));
        if (runs(item, holidays, currentDate)) return show(item, holidays, currentDate, only);
        if (only) checkTypes(item.types);        // 沒開的日子：維持只看這種車（圖是空的），並告知哪天有開
        const near = [nearest(item, holidays, currentDate, -1), nearest(item, holidays, currentDate, 1)].filter(Boolean);
        const text = document.querySelector('#bottom-bar span');
        if (text) text.textContent = `${item.name} 這天沒有行駛，最近的行駛日：${near.map(d => dayText(d, currentDate)).join('、')}`;
    }

    return { fill, dateChanged };
})();

// 縮放到整段行程一眼看完：起訖站都在畫面內，時間約佔寬度七成
function fitToSpan(dep, arr) {
    const wrapper = document.getElementById('canvas-wrapper');
    const room = wrapper.clientHeight - CONFIG.paddingTop - 100;
    if (room > 0 && loopKm > 0) CONFIG.scaleY = CONFIG.scaleY_fit = Math.min(room / loopKm, CONFIG.scaleY);
    CONFIG.scaleX = Math.min(wrapper.clientWidth * 0.7 / Math.max(arr - dep, 20), 40);
    camera.x = timeToX((dep + arr) / 2) - wrapper.clientWidth / 2;
    redrawAll();
}

async function loadSystemMenu() {
    try {
        // 🌟 核心新增：強制程式在這裡等，直到 GlowSans 等所有字體載入完畢！
        await document.fonts.ready;

        const res = await fetch('data/global.json', { cache: 'no-cache' });
        const globalData = await res.json();
        const container = document.getElementById('system-menu-container');

        // 字體等完了，資料也抓完了，這時才隱藏 Loading，顯示完美的字體首頁！
        document.getElementById('loading-overlay').classList.add('hidden');

        // 沒分地區的國家排前面（小卡片），有分地區的排最後、佔滿整列，系統再多也不會把別國往下推
        const { countries } = globalData;
        [...countries.filter(c => !c.groups), ...countries.filter(c => c.groups)]
            .forEach(country => container.appendChild(makeCountryCard(country)));
    } catch (e) {
        console.error("無法載入系統清單", e);
    }
}

// ==========================================
// 🌟 綁定「回到首頁」按鈕 (終極重置版)
// ==========================================
function bindHomeButton() {
    const btnHome = document.getElementById('btn-home');

    if (!btnHome || isHomeBound) return; // 如果綁過就直接退場
    isHomeBound = true;
    btnHome.addEventListener('click', goHome);
}

function goHome() {
    // 1. 停止背景的重繪計時器
    if (renderIntervalId) {
        clearInterval(renderIntervalId);
        renderIntervalId = null;
    }

    // 2. 清空畫布
    const canvas = document.getElementById('diaCanvas');
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    // 🌟 3. 核心修復：回到首頁時，強制清空所有選取狀態與抽屜！
    selectedTrain = null;
    selectedStation = null;
    const panel = document.getElementById('bottom-bar');
    if (panel) {
        panel.classList.remove('expanded'); // 強制收合抽屜
        if (typeof updateBottomPanel === 'function') updateBottomPanel(null); // 還原文字
    }

    // 清空搜尋框
    const searchInput = document.getElementById('search-input');
    const searchResults = document.getElementById('search-results');
    if (searchInput) searchInput.value = '';
    if (searchResults) searchResults.style.display = 'none';

    // 4. 轉場動畫：隱藏主畫面，顯示首頁選單
    document.getElementById('app').style.display = 'none';
    document.getElementById('landing-page').style.display = 'block';
}

// 每分鐘自動重繪 (讓時間軸往前推)
function startClock() {
    if (renderIntervalId) clearInterval(renderIntervalId);
    renderIntervalId = setInterval(() => {
        requestAnimationFrame(redrawAll);
    }, 60000);
}

// 側欄的月曆、平日／土休日按鈕改成 currentDate（不觸發載入）
function showDate() {
    const calendar = document.getElementById('datePicker')._flatpickr;
    if (calendar && calendar.config) calendar.setDate(currentDate, false);      // 銷毀後的月曆還掛在元素上，但已經沒有設定
    document.querySelectorAll('#weekendSelectContainer .weekend-btn').forEach((b, i) =>
        b.classList.toggle('active', (i === 1) === (currentDate === 'holiday')));
}

// ==========================================
// 🌟 高畫質 Canvas 初始化工具 (解決模糊問題)
// ==========================================
function initCanvas(canvasId, wrapperId) {
    const canvas = document.getElementById(canvasId);
    const wrapper = document.getElementById(wrapperId);
    const ctx = canvas.getContext('2d');

    const dpr = window.devicePixelRatio || 1;

    // 🌟 加上 Math.round，確保不會產生小數點像素造成的邊緣模糊
    const displayWidth = Math.round(wrapper.clientWidth);
    const displayHeight = Math.round(wrapper.clientHeight);

    canvas.width = displayWidth * dpr;
    canvas.height = displayHeight * dpr;
    canvas.style.width = displayWidth + 'px';
    canvas.style.height = displayHeight + 'px';

    ctx.scale(dpr, dpr);

    return { canvas, ctx };
}

// ==========================================
// 🌟 動態過濾車種按鈕顯示 (嚴格檢驗停靠版)
// 確保只停 1 站的轉乘車 (空港急行) 會顯示，但通過不停的車 (ラピート) 會隱藏
// ==========================================
function updateTrainTypeVisibility() {
    if (!settings || !settings.view_presets || !currentRouteView) return;

    let selectedSegments = settings.view_presets[currentRouteView].lines || [];
    
    // strict_segments 的視圖不畫他線列車，只在轉乘站交會的車種也不該有按鈕（與 drawTrains 一致）
    const strictSegIds = settings.view_presets[currentRouteView].strict_segments
        ? new Set(selectedSegments.map(l => typeof l === 'string' ? l : l.id)) : null;

    // 1. 取得當前視角「真正有畫出來的」所有車站 ID
    let segmentsData = getProcessedSegments(selectedSegments, topology);
    let activeStationIds = new Set();
    
    segmentsData.forEach(data => {
        data.stations.forEach(st => {
            activeStationIds.add(String(st.id));
        });
    });

    // 2. 找出「目前畫布上」真正有交集的車種清單
    let visibleTypes = new Set();
    
    timetable.forEach(train => {
        if (!train.segments) return;
        
        let hasValidStop = false;
        
        // 嚴格檢查這班車的每一個停靠紀錄
        for (let seg of train.segments) {
            if (strictSegIds && !strictSegIds.has(seg.id)) continue;
            for (let i = 0; i < seg.s.length; i++) {
                let st_id = String(seg.s[i]);
                let v_status = seg.v[i]; // 取出這個站的停靠狀態
                
                // 🌟 核心升級：必須踩在畫布的車站上，而且「絕對不能是通過站 (v !== 2)」！
                if (activeStationIds.has(st_id) && v_status !== 2) {
                    hasValidStop = true;
                    break; 
                }
            }
            if (hasValidStop) break;
        }
        
        // 只要有任何一個「實質停靠」，就放行！
        if (hasValidStop) {
            visibleTypes.add(train.type);
        }
    });

    // 3. 掃描右側面板的所有車種按鈕，控制顯示或隱藏
    let typeButtons = document.querySelectorAll('#train-type-container .pill-btn');

    typeButtons.forEach(btn => {
        let typeName = btn.innerText.trim();

        // 防呆：全選 / 全部不選 的按鈕絕對不能被隱藏
        if (btn.id === 'btn-all-trains' || btn.id === 'btn-no-trains') return;

        if (visibleTypes.has(typeName)) {
            btn.style.display = 'inline-block';
        } else {
            btn.style.display = 'none';
        }
    });

    // 4. 群組容器：若群組內所有 pill-btn 都被隱藏，整個群組也隱藏
    document.querySelectorAll('#train-type-container .train-type-group').forEach(groupDiv => {
        const haVisible = Array.from(groupDiv.querySelectorAll('.pill-btn'))
            .some(b => b.style.display !== 'none');
        groupDiv.style.display = haVisible ? '' : 'none';
    });
}

// ==========================================
// 📱 點擊頁籤時，控制面板左右滑動
// ==========================================
window.switchStationTab = function(index) {
    const scrollContainer = document.getElementById('bottom-scroll-container');
    if (scrollContainer) {
        const width = scrollContainer.clientWidth;
        scrollContainer.scrollTo({ left: index * width, behavior: 'smooth' });
    }
};

// ==========================================
// 📱 監聽使用者的「手指左右滑動」，動態更新頁籤的底線！
// ==========================================
document.addEventListener('scroll', function(e) {
    if (e.target.id === 'bottom-scroll-container' && e.target.classList.contains('is-station')) {
        const tabUp = document.getElementById('tab-up');
        const tabDown = document.getElementById('tab-down');
        
        if (tabUp && tabDown && window.innerWidth <= 768) {
            // 如果滾動超過一半，就判定切換到下一頁
            const scrollLeft = e.target.scrollLeft;
            const halfWidth = e.target.clientWidth / 2;
            
            if (scrollLeft > halfWidth) {
                tabUp.classList.remove('active');
                tabDown.classList.add('active');
            } else {
                tabUp.classList.add('active');
                tabDown.classList.remove('active');
            }
        }
    }
}, true); // 使用 Capture 模式確保能捕捉到內部 div 的 scroll 事件

// ==========================================
// 🗺️ 路網圖選線：在地理路網圖上拖出路徑 → 轉成 view preset 切片 → 顯示沿線運行圖
// 座標來自 json/stations_geo.json（tools/build_station_geo.py 產生），沒有此檔的系統不顯示按鈕
// ==========================================
const CUSTOM_VIEW_KEY = '__custom_path';
const networkCountries = [];   // 有全國路網圖的國家（data/global.json 的 network）

const NetworkMap = (() => {
    const modal = document.getElementById('network-map-modal');
    const openBtn = document.getElementById('btn-network-map');
    const mapCanvas = document.getElementById('network-map-canvas');
    const mapCtx = mapCanvas.getContext('2d');
    const summaryEl = document.getElementById('network-map-summary');
    const applyBtn = document.getElementById('network-map-apply');
    const clearBtn = document.getElementById('network-map-clear');
    const transferBtn = document.getElementById('network-map-transfer');

    const modeBtns = modal.querySelectorAll('button[data-mode]');
    const footerEl = modal.querySelector('.network-map-footer');
    const titleEl = document.getElementById('network-map-title');
    const hintEl = modal.querySelector('.network-map-hint');
    const legendEl = document.getElementById('network-map-legend');
    const defaultHint = hintEl.textContent;

    let geo = null;      // stationId → [lon, lat]
    let schematic = null; // stationId → [x, y]（示意圖，tools/schematic_layout.py 產生；y 向上）
    let schematicBends = {}; // "站A|站B" → 兩站之間的轉角點 [[x, y], ...]，轉彎不必落在車站上
    let mode = 'geo';    // 'schematic' | 'geo'
    let graph = null;    // { topology, nodes: Map(id → node), segments: [[node...]] }
    let view = null;     // 世界座標 → 螢幕：sx = x * k + tx
    let fitK = 1;
    let path = [];       // 選取的車站 ID 序列；首尾同站代表環狀
    let synced = '';     // 與運行圖一致時的 path（pathKey）；之後沒改過，再打開就換成運行圖當時的路線
    let seeded = '';     // 這次打開時由運行圖帶入的 path（pathKey），原封不動按「顯示運行圖」只要關閉
    let current = null;  // 運行圖目前的路線不能當成 path 時（有支線、選站模式）改以底色標示 { name, chains: [[車站 ID...]], ids }
    let hovered = null;
    let gesture = null;  // 'press'（按在車站上，還沒分出點或拖）| 'draw' | 'pan' | 'pinch'
    let options = [];    // 起訖相同的幾種走法 [{ ids, km, label, title }]，見 findOptions
    let lastPos = null;
    let pinchPrev = null;
    let loadToken = 0;
    let rafId = 0;
    let pickCallback = null;   // 選站模式（轉乘查詢）：完成時收到 [起站, 迄站]，取消時收到 null
    const pointers = new Map();
    const labelWidths = new Map();

    // 全國路網圖（跨系統瀏覽）：{ topology, transfers, weights, members, groups, ... }；null = 目前系統自己的路網圖。
    // 兩者共用畫布與縮放平移，開啟時把系統的狀態存進 saved，關閉時還原
    let net = null, saved = null, netToken = 0;
    let shownIds = new Set();  // 上次實際畫出圓點的車站（全國路網圖縮小時只有這些點得到）
    let tapStart = null, pressHit = null;   // 按下的位置與車站；移動超過 TAP_SLOP 才算拖曳
    let focus = null;          // 全國路網圖點選的車站：下方列出經過的路線（與已選路徑互不影響）
    // 選線中的路徑 = base（已定案的部分）＋依序經過 vias（指標滑過的車站）的路線，見 extendTo
    let base = [], vias = [];
    let searches = new Map();  // 這次拖曳用過的搜尋，見 routeThrough
    let netCountry = null;     // 目前的運行圖是從哪個全國路網圖選線來的（側欄按鈕可回去改）
    const netCache = new Map();
    const browsing = () => !!net && !pickCallback;   // 全國路網圖：點車站是看路線，不是選起訖

    // 等時圈：{ origin, date, time, limit, focus, reached: Map(站 id → worker 的結果) | null, hops, pieces, message }；null = 沒開。
    // limit＝拉桿拉到第幾分鐘
    let iso = null, isoToken = 0;
    const isoEl = document.getElementById('network-iso');

    const isOpen = () => modal.style.display !== 'none';
    const isClosed = () => path.length > 3 && path[0] === path[path.length - 1];
    const nodeName = (id) => graph.nodes.get(id).name;

    // ---------- 資料 ----------
    async function load(dirPath) {
        const token = ++loadToken;
        geo = null; schematic = null; graph = null; view = null; path = []; hovered = null; options = [];
        openBtn.style.display = 'none';
        if (!dirPath) {     // 臨時組合：沒有自己的路網圖，按鈕回到全國路網圖
            openBtn.style.display = '';
            return;
        }
        netCountry = null;
        try {
            const res = await fetch(dirPath + 'stations_geo.json', { cache: 'no-cache' });
            if (!res.ok) return;
            const data = await res.json();
            if (token !== loadToken) return; // 載入途中已切換到別的系統
            geo = data.stations;
            schematic = data.schematic || null;
            schematicBends = data.schematic_bends || {};
            mode = schematic ? 'schematic' : 'geo';
            openBtn.style.display = '';
        } catch (e) { /* 沒有座標檔就不提供路網圖 */ }
    }

    const activeTopology = () => (net ? net.topology : topology);

    function buildGraph() {
        const nodes = new Map();
        const topo = activeTopology();
        topo.segments.forEach(seg => {
            const seen = new Set();
            seg.stations.forEach((st, i) => {
                let node = nodes.get(st.id);
                if (!node) {
                    node = { id: st.id, name: st.name, x: null, y: null, segCount: 0, edges: [] };
                    nodes.set(st.id, node);
                }
                if (!seen.has(st.id)) { seen.add(st.id); node.segCount++; }
                if (i === 0) return;
                const prev = seg.stations[i - 1];
                const km = Math.max(Math.abs(st.km - prev.km), 0.01);
                nodes.get(prev.id).edges.push({ to: st.id, segId: seg.id, i: i - 1, j: i, km });
                node.edges.push({ to: prev.id, segId: seg.id, i, j: i - 1, km });
            });
        });

        // settings.map_transfers：只在路網圖相連的轉乘（不同站 id、運行圖互不影響），
        // 如組合系統的新幹線站↔在來線站、黒部宇奈月温泉↔新黒部。路徑可經此換線，轉成視圖時在此斷開。
        // 第三項 "walk"（東京↔大手町）：可步行換線，但不算同一站；本來就有鐵路直接相連的不必再連
        ((net ? net.transfers : settings.map_transfers) || []).forEach(([a, b, kind]) => {
            if (!nodes.has(a) || !nodes.has(b)) return;
            const walk = kind === 'walk';
            if (walk && nodes.get(a).edges.some(e => e.to === b)) return;
            nodes.get(a).edges.push({ to: b, segId: null, transfer: true, walk, km: 0.3 });
            nodes.get(b).edges.push({ to: a, segId: null, transfer: true, walk, km: 0.3 });
        });

        const segments = topo.segments.map(seg => seg.stations.map(st => nodes.get(st.id)));
        const railSegs = new Set(topo.segments.filter(s => s.map_style === 'rail').map(s => s.id));
        return { topology: topo, nodes, segments, railSegs };
    }

    // 依目前模式（示意圖/地理）設定各站的世界座標，並記下每站所在線路的走向供站名擺放
    function applyPositions() {
        graph.nodes.forEach(n => { n.x = null; n.y = null; });
        if (mode === 'schematic' && schematic) {
            graph.nodes.forEach(n => {
                const p = schematic[n.id];
                if (p) { n.x = p[0]; n.y = -p[1]; }
            });
        } else {
            // 等距圓柱投影，經度依平均緯度縮放，避免高緯度地區被橫向拉寬
            const placed = [...graph.nodes.values()].filter(n => geo[n.id]);
            const lat0 = placed.reduce((s, n) => s + geo[n.id][1], 0) / Math.max(placed.length, 1);
            const cosLat = Math.cos(lat0 * Math.PI / 180);
            placed.forEach(n => { n.x = geo[n.id][0] * cosLat; n.y = -geo[n.id][1]; });
        }
        graph.nodes.forEach(n => {
            let dx = 0, dy = 0;
            n.hop = Infinity;   // 到最近鄰站的距離（世界座標），全國路網圖依此決定要不要畫圓點
            if (n.x !== null) {
                n.edges.forEach(e => {
                    const m = graph.nodes.get(e.to);
                    if (e.transfer || m.x === null) return;
                    const len = Math.hypot(m.x - n.x, m.y - n.y) || 1;
                    n.hop = Math.min(n.hop, len);
                    dx += Math.abs(m.x - n.x) / len;
                    dy += Math.abs(m.y - n.y) / len;
                });
            }
            n.horizontal = dx > dy * 1.5; // 水平線上的站，站名放上下才不會壓到線
        });
    }

    // 沒有示意座標的系統只有地理圖，不顯示切換鈕
    function syncModeButtons() {
        modeBtns[0].parentElement.style.display = schematic ? '' : 'none';
        modeBtns.forEach(b => b.classList.toggle('active', b.dataset.mode === mode));
    }

    function setMode(newMode) {
        if (newMode === mode) return;
        mode = newMode;
        syncModeButtons();
        applyPositions();
        fitView();
        if (iso?.reached) { buildIsoPieces(); fitIso(); }
        requestDraw();
    }

    // ---------- 尋路 ----------
    function heapPush(h, item) {
        h.push(item);
        for (let i = h.length - 1; i > 0;) {
            const p = (i - 1) >> 1;
            if (h[p][0] <= h[i][0]) break;
            [h[p], h[i]] = [h[i], h[p]]; i = p;
        }
    }
    function heapPop(h) {
        const top = h[0], last = h.pop();
        if (h.length) {
            h[0] = last;
            for (let i = 0; ;) {
                const l = 2 * i + 1, r = l + 1;
                let m = i;
                if (l < h.length && h[l][0] < h[m][0]) m = l;
                if (r < h.length && h[r][0] < h[m][0]) m = r;
                if (m === i) break;
                [h[m], h[i]] = [h[i], h[m]]; i = m;
            }
        }
        return top;
    }

    // 以里程為權重（可換成別的成本）的最短路徑；avoid 內的車站不可經過（終點除外）
    function shortestPath(from, to, avoid = null, cost = kmCost) {
        const dist = new Map([[from, 0]]);
        const prev = new Map();
        const heap = [[0, from]];
        while (heap.length) {
            const [d, id] = heapPop(heap);
            if (id === to) break;
            if (d > dist.get(id)) continue;
            for (const e of graph.nodes.get(id).edges) {
                if (avoid && avoid.has(e.to) && e.to !== to) continue;
                const nd = d + cost(e, id);
                if (nd < (dist.get(e.to) ?? Infinity)) {
                    dist.set(e.to, nd); prev.set(e.to, id); heapPush(heap, [nd, e.to]);
                }
            }
        }
        if (!dist.has(to)) return null;
        const ids = [to];
        while (ids[ids.length - 1] !== from) ids.push(prev.get(ids[ids.length - 1]));
        return { ids: ids.reverse(), km: dist.get(to) };
    }

    // 里程成本，列出其他走法時用。轉乘要有代價，才不會為了省幾百公尺在平行的兩家公司之間跳來跳去；
    // 新幹線與在來線里程幾乎一樣，由 rail 倍率決定偏向哪個
    function kmCost(e, rail = 2) {
        if (!net) return e.km;
        if (e.transfer) return 8;
        const km = e.km * (net.detour[e.segId] || 1);     // 班次少的路線加成本，名古屋→京都才不會走里程較短的草津線
        return graph.railSegs.has(e.segId) ? km * rail : km;
    }

    // 選線的成本：經過的車站越少越優先（里程只佔小部分，免得繞遠路）。站少的線沒有中間站可以指定，
    // 所以當預設；想走站多的線，滑過它的中間站即可。local = 已指定走在來線，不再換回新幹線
    function stopCost(e, local) {
        if (e.transfer) return 8;
        const km = e.km * (net?.detour[e.segId] || 1);
        return 1 + km * (local && graph.railSegs.has(e.segId) ? 1 : 0.1);
    }

    // 可互相轉乘的站視為同一個點：不管按到新幹線的東京還是在來線的東京都一樣
    function sameSpot(a, b) {
        if (a === b) return true;
        const seen = new Set([a]), todo = [a];
        while (todo.length) for (const e of graph.nodes.get(todo.pop()).edges) {
            if (!e.transfer || e.walk || seen.has(e.to)) continue;
            if (e.to === b) return true;
            seen.add(e.to); todo.push(e.to);
        }
        return false;
    }
    // 與 id 算同一站的所有站（含自己）
    function spotOf(id) {
        const ids = [id];
        for (let i = 0; i < ids.length; i++)
            graph.nodes.get(ids[i]).edges.forEach(e => { if (e.transfer && !e.walk && !ids.includes(e.to)) ids.push(e.to); });
        return ids;
    }
    const isTransferHop = (a, b) => graph.nodes.get(a).edges.some(e => e.to === b && e.transfer);

    const hopKm = (a, b) => Math.min(...graph.nodes.get(a).edges.filter(e => e.to === b).map(e => e.km));
    const pathKm = (ids = path) => ids.slice(1).reduce((s, id, n) => s + (net && isTransferHop(ids[n], id) ? 0 : hopKm(ids[n], id)), 0);

    // 頭尾的轉乘沒有意義（停在哪一家的站都一樣），去掉
    const trimTail = (ids) => { while (net && ids.length > 1 && isTransferHop(ids[ids.length - 2], ids[ids.length - 1])) ids.pop(); };
    const trimHead = (ids) => { while (net && ids.length > 1 && isTransferHop(ids[0], ids[1])) ids.shift(); };

    // 從 costs（狀態 → 起始成本）出發的最少站數搜尋；avoid 內的車站不可經過。
    // 狀態是「站＋搭哪條線來的」（"站id\n路線id"）：換線要有代價，才不會為了少停一兩站岔去並行的線又繞回來。
    // reach(targets) 只算到找得到 targets 為止，下次再從停下的地方接著算（拖曳時終點一直在變，起點不變）
    const LINE_CHANGE = 3;
    const stateNode = (key) => key.slice(0, key.indexOf('\n'));
    function stopSearch(costs, avoid, local) {
        const dist = new Map(costs), prev = new Map(), settled = new Map();   // settled：站 → [[狀態, 成本]]
        const heap = [];
        costs.forEach((d, key) => heapPush(heap, [d, key]));
        const reach = (targets) => {
            let limit = Infinity;       // 停在其他轉乘鄰站、搭別條線來的也留著，下一站可能接得更好
            targets.forEach(id => (settled.get(id) || []).forEach(([, d]) => { limit = Math.min(limit, d + 16); }));
            while (heap.length && heap[0][0] <= limit) {
                const [d, key] = heapPop(heap);
                if (d > dist.get(key)) continue;
                const id = stateNode(key), line = key.slice(id.length + 1);
                if (settled.has(id)) settled.get(id).push([key, d]); else settled.set(id, [[key, d]]);
                if (targets.includes(id)) limit = Math.min(limit, d + 16);
                for (const e of graph.nodes.get(id).edges) {
                    if (avoid.has(e.to)) continue;
                    const nd = d + stopCost(e, local) + (line && !e.transfer && line !== e.segId ? LINE_CHANGE : 0);
                    const next = `${e.to}\n${e.transfer ? '' : e.segId}`;
                    if (nd < (dist.get(next) ?? Infinity)) {
                        dist.set(next, nd); prev.set(next, key); heapPush(heap, [nd, next]);
                    }
                }
            }
            const found = new Map(targets.flatMap(id => settled.get(id) || []).filter(([, d]) => d <= limit));
            return found.size ? found : null;
        };
        return { prev, reach };
    }
    const startState = (ids) => new Map(ids.map(id => [`${id}\n`, 0]));
    const cheapest = (costs) => [...costs].reduce((a, b) => (b[1] < a[1] ? b : a));
    const traceBack = (prev, key) => {
        const keys = [key];
        while (prev.has(key)) keys.push(key = prev.get(key));
        return keys.reverse();
    };

    // 目前的路徑就此定案，之後從終點接下去；只有起點一站時，從它的哪個轉乘鄰站出發都可以
    function startVias() {
        const last = path[path.length - 1];
        const nodes = path.length === 1 && net ? spotOf(last) : [last];
        const railHop = (a, b) => graph.nodes.get(a).edges.some(e => e.to === b && graph.railSegs.has(e.segId));
        base = path.slice();
        searches = new Map();
        vias = [{ nodes,
            local: path.length > 1 && !path.some((id, n) => n && railHop(path[n - 1], id)) }];
    }

    // 滑過的車站。kind：只有在來線 'local'、只有新幹線 'rail' 的站，看得出使用者要走哪種。
    // at：指標最靠近該站時的位置（世界座標）
    function addVia(id, at) {
        const isRail = (e) => graph.railSegs.has(e.segId);
        const edges = spotOf(id).flatMap(x => graph.nodes.get(x).edges.filter(e => !e.transfer));
        vias.push({
            id, at, nodes: net ? spotOf(id) : [id],
            kind: !edges.some(isRail) ? 'local' : edges.every(isRail) ? 'rail' : null,
        });
    }

    // 依序經過 stops（vias 的一部分）的路線。每站保留停在各轉乘鄰站的成本，後面的站才能回頭改變前面走哪條線
    // （東京→品川先接新幹線，再滑到川崎就整段改走在來線）
    function routeThrough(stops) {
        let costs = startState(stops[0].nodes), local = stops[0].local, key = '';
        let passed = new Set(base.slice(0, -1));       // 已走過的站，不走回頭路
        const prevs = [];
        for (let i = 1; i < stops.length; i++) {
            const v = stops[i];
            // 終點只有在來線不代表全程要走在來線（東京→大阪）；成為中間站才算指定
            const useLocal = local || (i < stops.length - 1 && v.kind === 'local');
            const from = costs;
            const reach = (avoid, name) => {
                if (!searches.has(name)) searches.set(name, stopSearch(from, avoid, useLocal));
                const search = searches.get(name), found = search.reach(v.nodes);
                if (found) prevs.push(search.prev);
                return found;
            };
            costs = reach(passed, `${key}|${useLocal}`) || reach(new Set(), `${key}|${useLocal}|back`);
            if (!costs) return null;
            local = v.kind ? v.kind === 'local' : local;
            key += `|${v.id}`;
            if (i < stops.length - 1) {
                passed = new Set(base.slice(0, -1).concat(unwind(prevs, costs)));
                v.nodes.forEach(id => passed.delete(id));
            }
        }
        const route = [];
        base.slice(0, -1).concat(unwind(prevs, costs)).forEach(id => {   // 萬一重複經過同一站，去掉中間繞的那圈
            const at = route.indexOf(id);
            if (at >= 0) route.length = at;
            route.push(id);
        });
        return route;
    }

    function unwind(prevs, costs) {
        let keys = [cheapest(costs)[0]];
        for (let i = prevs.length - 1; i >= 0; i--) keys = traceBack(prevs[i], keys[0]).concat(keys.slice(1));
        return keys.map(stateNode).filter((id, n, all) => id !== all[n - 1]);
    }

    // 點到路線（世界座標）的距離，單位為畫面上的 px
    function distanceTo(p, line) {
        let best = Infinity;
        for (let i = 1; i < line.length; i++) {
            const a = line[i - 1], b = line[i], dx = b.x - a.x, dy = b.y - a.y;
            const t = Math.min(Math.max(((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy || 1), 0), 1);
            best = Math.min(best, Math.hypot(a.x + dx * t - p.x, a.y + dy * t - p.y));
        }
        return best * view.k;
    }

    // 先找起點到終點最好的路線；滑過的站若指標其實離這條路線更近（並行的線擦到而已）就不算數，
    // 否則把離得最遠的那站定為必經、重找，直到沒有滑過的站被漏掉
    const VIA_APART = 8;   // px，車站與路線在畫面上靠得比這更近就分不出要走哪條
    function routeVias() {
        let stops = [vias[0], vias[vias.length - 1]], found = false;
        for (let n = 0; n < 40; n++) {
            const route = routeThrough(stops);
            if (!route) break;
            found = true;
            path = route;
            const line = route.map(id => graph.nodes.get(id)).filter(m => m.x !== null)
                .flatMap((m, i, all) => (i ? [...(bendsBetween(all[i - 1].id, m.id) || []), m] : [m]));
            let missed = null, far = 0;
            vias.forEach(v => {
                const m = v.at && graph.nodes.get(v.id);
                if (!m || m.x === null || stops.includes(v) || distanceTo(m, line) <= VIA_APART) return;
                const off = distanceTo(v.at, line);
                if (off > far && off > Math.hypot(m.x - v.at.x, m.y - v.at.y) * view.k) { missed = v; far = off; }
            });
            if (!missed) break;
            // 指定走在來線只回溯到前一個滑過的新幹線站：新大阪→東京→小山→仙台，東京以前不受小山影響
            const anchor = missed.kind !== 'local' ? null : vias.slice(1, vias.indexOf(missed)).reverse()
                .find(v => v.kind !== 'local' && v.nodes.some(id => route.includes(id)));
            stops = vias.filter(v => stops.includes(v) || v === missed || v === anchor);
        }
        return found;
    }

    // 拖曳經過車站 id 時更新路徑；回傳路徑是否有變。pos = 指標在畫面上的位置，省略時視為正好在車站上
    function extendTo(id, pos = null) {
        const last = path[path.length - 1], node = graph.nodes.get(id);
        const at = pos ? { x: (pos.x - view.tx) / view.k, y: (pos.y - view.ty) / view.k } : { x: node.x, y: node.y };
        if (id === last || (net && sameSpot(id, last))) {
            const v = vias[vias.length - 1], off = (p) => Math.hypot(p.x - node.x, p.y - node.y);
            if (v.at && off(at) < off(v.at)) v.at = at;
            return false;
        }

        if (isClosed()) {
            // 已成環：只有退回成環前那一站才解開，其餘忽略，避免手一滑把整圈收掉
            if (id !== path[path.length - 2]) return false;
            path.pop();
            startVias();
            return true;
        }

        const spot = net ? spotOf(id) : [id];
        if (spot.includes(path[0]) && path.length >= 3) {
            // 繞回起點：不走回頭路的接回距離比已走的短很多，才當成畫了一圈；否則視為拖回起點
            const back = shortestPath(last, path[0], new Set(path));
            if (back && back.km < pathKm() * 0.5) {
                path.push(...back.ids.slice(1));
                return true;
            }
        }

        // 滑到已選或滑過的車站 = 收回到那一站。其餘往前接；只有往回走近很多時才先收回到分岔的那一站
        // （在竹南後改往海線拖 = 收回到竹南再走海線）
        const old = path, oldBase = base, oldVias = vias;
        const again = vias.findIndex((v, i) => i && v.nodes.some(x => spot.includes(x)));
        let keep = path.findIndex(x => spot.includes(x));
        const rewind = keep >= 0;
        if (again > 0) {
            vias = vias.slice(0, again);
        } else {
            if (!rewind) {
                keep = path.length - 1;
                const from = startState([last]);
                const free = stopSearch(from, new Set(), false), ends = free.reach(spot);
                if (!ends) return false;
                const [end, cost] = cheapest(ends);
                const joint = traceBack(free.prev, end).map(stateNode).slice(1).reverse().find(x => path.includes(x));
                if (joint !== undefined) {
                    const ahead = stopSearch(from, new Set(path), false).reach(spot);
                    if (!ahead || cheapest(ahead)[1] > cost * 2) keep = path.indexOf(joint);
                }
            }
            if (keep < base.length - 1 || (rewind && keep === base.length - 1)) {
                path = path.slice(0, keep + 1);
                startVias();
                if (rewind) return true;
            } else {
                const drop = vias.findIndex((v, i) => {
                    const n = path.findIndex(x => v.nodes.includes(x));
                    return i && (rewind ? n >= keep : n > keep);
                });
                if (drop > 0) vias = vias.slice(0, drop);
                else vias = vias.slice();
            }
        }
        addVia(id, at);
        if (routeVias()) return true;
        path = old; base = oldBase; vias = oldVias;
        return false;
    }

    // 起訖之間的其他走法（山線／海線、JR／阪急／京阪、在來線／新幹線），供使用者直接挑。
    // 走過的區間逐次加成本再找一次，就會依序換到別條路；第一個固定是目前的路徑。
    // 停靠站完全相同的並行路線（山手線與京浜東北線）不必分：運行圖依車站畫，兩線的車都會出現
    const MAX_OPTIONS = 5;
    function findOptions() {
        options = [];
        if (path.length < 2 || isClosed() || pickCallback) return;
        const from = path[0], to = path[path.length - 1];
        const hopKey = (a, b) => (a < b ? `${a}|${b}` : `${b}|${a}`);
        const used = new Map();
        const routes = [];
        // 沿途路線 → 里程。同一條線分段收錄的（東海道本線(熱海-豊橋)）合併；只叫「本線」的加上公司名
        const segById = new Map(graph.topology.segments.map(s => [s.id, s]));
        const lineName = (seg) => {
            const name = seg.name.replace(/[(（][^()（）]*[)）]$/, '');
            return name === '本線' && seg.member ? `${seg.member.name}本線` : name;
        };
        const linesOf = (ids) => {
            const lines = new Map();
            const slices = pathToSlices(ids);
            slices.forEach(sl => {
                const seg = segById.get(sl.id), name = lineName(seg);
                const km = Math.abs(seg.stations[sl.to].km - seg.stations[sl.from].km);
                lines.set(name, (lines.get(name) || 0) + km);
            });
            return { lines, legs: slices.length };
        };
        const add = (ids) => {
            trimTail(ids);
            trimHead(ids);
            const hops = new Set();
            ids.slice(1).forEach((id, n) => {
                const key = hopKey(ids[n], id);
                hops.add(key);
                used.set(key, (used.get(key) || 0) + 1);
            });
            if (ids.length > 1) routes.push({ ids, hops, km: pathKm(ids), ...linesOf(ids) });
        };
        const search = (cost) => { const p = shortestPath(from, to, null, cost); if (p) add(p.ids); };

        add(path.slice());
        search((e) => stopCost(e, false));
        if (net) search((e) => kmCost(e, 0.5));
        search((e) => kmCost(e));
        for (let n = 0; n < 8; n++) search((e, id) => kmCost(e) * 1.5 ** (used.get(hopKey(id, e.to)) || 0));

        // 太繞的、換太多條線的、與前面的走法只差一小段的不列
        const limit = Math.min(...routes.map(o => o.km)) * 1.8;
        const maxLines = Math.min(...routes.map(o => o.lines.size)) + 5;
        const ownKm = (a, b) => a.ids.slice(1).reduce((s, id, n) =>
            s + (b.hops.has(hopKey(a.ids[n], id)) || (net && isTransferHop(a.ids[n], id)) ? 0 : hopKm(a.ids[n], id)), 0);
        const kept = [];
        routes.forEach((o, n) => {
            if (kept.length >= MAX_OPTIONS || (n && (o.km > limit || o.lines.size > maxLines))) return;
            // 粗略拖曳容易擦到別條線的車站（新富士），混進一小段新幹線：換線較少的走法即使很像也要列出來
            if (kept.every(k => ownKm(o, k) >= o.km * 0.2 || (k === routes[0] && o.legs < k.legs))) kept.push(o);
        });
        if (kept.length < 2) return;

        // 標籤：只寫各走法不同的部分，取里程最長的兩條路線
        const weights = (net ? net.weights : window.globalStationWeights) || {};
        options = kept.map(o => {
            const names = [...o.lines.keys()];
            const own = names.filter(name => !kept.every(k => k.lines.has(name)));
            const top = [...own].sort((a, b) => o.lines.get(b) - o.lines.get(a)).slice(0, 2);
            const ends = [from, to].map(nodeName);
            const via = o.ids.filter(id => !ends.includes(nodeName(id)) && !kept.some(k => k !== o && k.ids.includes(id)))
                .reduce((a, b) => (a === null || (weights[b] || 0) > (weights[a] || 0) ? b : a), null);
            return { ids: o.ids, km: o.km, title: names.join('、'), via,
                label: own.filter(name => top.includes(name)).join('・') };
        });
        // 路線名分不出來時（同一條線的不同支線）改用只有這個走法才經過的車站
        const count = (label) => options.filter(o => o.label === label).length;
        const vague = options.filter(o => !o.label || count(o.label) > 1);
        vague.forEach(o => { if (o.via !== null) o.label = `${o.label ? o.label + ' ' : ''}經 ${nodeName(o.via)}`; });
        options.forEach(o => { o.label = o.label || o.title; });
    }

    // 車站序列 → view preset 的 lines 切片 [{id, from, to}]
    function pathToSlices(ids = path) {
        // 同一段鐵軌可能屬於多條路段（如山手線與東北本線），以 DP 挑出切片數最少的組合
        const continues = (p, e) => p.segId === e.segId && p.j === e.i && (p.j - p.i) === (e.j - e.i);
        let layer = null;
        for (let n = 1; n < ids.length; n++) {
            const cands = graph.nodes.get(ids[n - 1]).edges.filter(e => e.to === ids[n]);
            layer = cands.map(e => {
                if (!layer) return { e, cost: 1, prev: null };
                let best = null, bestCost = Infinity;
                layer.forEach(p => {
                    const c = p.cost + (continues(p.e, e) ? 0 : 1);
                    if (c < bestCost) { bestCost = c; best = p; }
                });
                return { e, cost: bestCost, prev: best };
            });
        }
        const hops = [];
        for (let cur = layer.reduce((a, b) => (b.cost < a.cost ? b : a)); cur; cur = cur.prev) hops.unshift(cur.e);

        const lines = [];
        const gap = Math.max(pathKm(ids) * 0.04, 0.5);
        let renamed = false;            // 剛換到站名不同的車站：兩段之間留空白，兩個站名才都印得出來
        hops.forEach((e, n) => {
            if (e.transfer) {           // 轉乘：前後各自成一個切片
                renamed = renamed || nodeName(ids[n]) !== nodeName(ids[n + 1]);
                return;
            }
            const last = lines[lines.length - 1];
            if (last && last.id === e.segId && last.to === e.i && (last.to > last.from) === (e.j > e.i)) last.to = e.j;
            else lines.push({ id: e.segId, from: e.i, to: e.j, ...(renamed && last ? { gap } : {}) });
            renamed = false;
        });
        return lines;
    }

    // ---------- 視角 ----------
    function resizeCanvas() {
        const dpr = window.devicePixelRatio || 1;
        const w = mapCanvas.clientWidth, h = mapCanvas.clientHeight;
        if (view && mapCanvas._w) {
            // 視窗縮放時維持畫面中心
            view.tx += (w - mapCanvas._w) / 2;
            view.ty += (h - mapCanvas._h) / 2;
        }
        mapCanvas._w = w; mapCanvas._h = h;
        mapCanvas.width = Math.round(w * dpr);
        mapCanvas.height = Math.round(h * dpr);
    }

    function fitView() {
        const pts = [...graph.nodes.values()].filter(n => n.x !== null);
        if (!pts.length) return;
        const xs = pts.map(n => n.x), ys = pts.map(n => n.y);
        const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
        graph.bounds = { minX, maxX, minY, maxY };
        const W = mapCanvas.clientWidth, H = mapCanvas.clientHeight, pad = 40;
        fitK = Math.min((W - pad * 2) / Math.max(maxX - minX, 1e-6), (H - pad * 2) / Math.max(maxY - minY, 1e-6));
        view = { k: fitK, tx: W / 2 - fitK * (minX + maxX) / 2, ty: H / 2 - fitK * (minY + maxY) / 2 };
    }

    function zoomAt(px, py, factor) {
        // 真實地圖都要能放大到看清市區的站距（世界座標 1 單位 = 緯度 1 度 ≈ 111 km；東京都心的站距約 0.5～1 km）
        const cityK = net || mode === 'geo' ? 111 * 400 : 0;
        const maxK = Math.max(cityK, net ? 0 : fitK * 60);
        const k = Math.min(Math.max(view.k * factor, fitK * 0.5), maxK);
        factor = k / view.k;
        view.tx = px - (px - view.tx) * factor;
        view.ty = py - (py - view.ty) * factor;
        view.k = k;
    }

    const toScreen = (n) => [n.x * view.k + view.tx, n.y * view.k + view.ty];

    function hitTest(px, py, pointerType) {
        const radius = pointerType === 'touch' ? 24 : 14;
        let best = null, bestD = radius * radius;
        graph.nodes.forEach(n => {
            if (n.x === null || (net && !shownIds.has(n.id))) return;
            const [sx, sy] = toScreen(n);
            const d = (sx - px) ** 2 + (sy - py) ** 2;
            if (d < bestD) { bestD = d; best = n.id; }
        });
        return best;
    }

    // 按下時優先抓路徑兩端（判定範圍較大），放開後才接得回原本的路徑
    function hitTestPress(px, py, pointerType) {
        const radius = pointerType === 'touch' ? 36 : 22;
        let best = null, bestD = radius * radius;
        if (!iso) [path[path.length - 1], path[0]].forEach(id => {
            const n = id !== undefined && graph.nodes.get(id);
            if (!n || n.x === null) return;
            const [sx, sy] = toScreen(n);
            const d = (sx - px) ** 2 + (sy - py) ** 2;
            if (d < bestD) { bestD = d; best = id; }
        });
        return best || hitTest(px, py, pointerType);
    }

    // ---------- 繪製 ----------
    function requestDraw() {
        if (!rafId) rafId = requestAnimationFrame(() => { rafId = 0; draw(); });
    }

    // 示意圖中 a → b 之間要經過的轉角點（世界座標）
    function bendsBetween(a, b) {
        if (mode !== 'schematic') return null;
        const fwd = schematicBends[`${a}|${b}`];
        const pts = fwd || schematicBends[`${b}|${a}`]?.slice().reverse();
        return pts ? pts.map(([x, y]) => ({ x, y: -y })) : null;
    }

    function strokeChain(nodes) {
        let prev = null;
        nodes.forEach(n => {
            if (!n || n.x === null) return; // 缺座標的車站直接跳過，連到下一個有座標的站
            const [sx, sy] = toScreen(n);
            if (!prev) {
                mapCtx.moveTo(sx, sy);
            } else {
                (bendsBetween(prev.id, n.id) || []).forEach(p => mapCtx.lineTo(...toScreen(p)));
                mapCtx.lineTo(sx, sy);
            }
            prev = n;
        });
    }

    const mapColors = () => (isDarkMode
        ? { bg: '#151515', line: '#5C5C5C', dot: '#D0D0D0', path: '#FFB300', text: '#FFFFFF', halo: '#151515' }
        : { bg: '#F7F7F7', line: '#BDBDBD', dot: '#555555', path: '#F57F17', text: '#111111', halo: '#F7F7F7' });

    // 線條樣式（segment 的 map_style，省略＝plain）：plain 一般實線、thick 粗實線、thin 細實線、
    // ticks 細線加橫紋（像鐵軌）、rail 黑白相間的鐵路符號（不用線色）。由粗到細畫，細線才不會被蓋住
    const LINE_STYLES = ['thick', 'plain', 'thin', 'ticks', 'rail'];
    const LINE_WIDTHS = { thick: 2, plain: 1, thin: 0.55, ticks: 0.55 };   // lineW 的倍數
    function strokeStyled(c, style, lineW, color, C, trace) {
        const stroke = (strokeStyle, width, dash = [], cap = 'round') => {
            c.strokeStyle = strokeStyle; c.lineWidth = width; c.lineCap = cap;
            c.setLineDash(dash);
            c.beginPath(); trace(); c.stroke();
        };
        if (style === 'rail') {
            stroke(C.text, lineW * 2);
            stroke(C.bg, lineW * 7 / 6, [7, 7], 'butt');
        } else {
            stroke(color, lineW * LINE_WIDTHS[style]);
            if (style === 'ticks') stroke(color, lineW * 2.4, [lineW * 0.6, lineW * 2.4], 'butt');
        }
        c.setLineDash([]); c.lineCap = 'round';
    }

    // 全國路網圖的圖例：各線條樣式代表的種類（network.json 的 line_kinds）
    function buildLegend() {
        const C = mapColors(), dpr = window.devicePixelRatio || 1;
        legendEl.replaceChildren(...(net.line_kinds || []).map(({ name, style }) => {
            const item = document.createElement('span'), cv = document.createElement('canvas'), c = cv.getContext('2d');
            cv.width = 36 * dpr; cv.height = 12 * dpr;
            c.scale(dpr, dpr);
            strokeStyled(c, style, 2.6, C.dot, C, () => { c.moveTo(4, 6); c.lineTo(32, 6); });
            item.append(cv, name);
            return item;
        }));
    }

    function draw() {
        if (!graph || !view) return;
        const W = mapCanvas.clientWidth, H = mapCanvas.clientHeight;
        // 同一格畫面內關掉又打開、上下的說明列也變了：ResizeObserver 看到的大小沒變，不會通知
        if (mapCanvas._w !== W || mapCanvas._h !== H) resizeCanvas();
        const dpr = window.devicePixelRatio || 1;
        const c = mapCtx;
        const C = mapColors();

        c.setTransform(dpr, 0, 0, dpr, 0, 0);
        c.fillStyle = C.bg;
        c.fillRect(0, 0, W, H);
        c.lineJoin = 'round';
        c.lineCap = 'round';

        // 全國路網圖：縮小時線細、站名稀疏，放大後才逐漸變粗、變密
        const zoom = net ? Math.max(Math.log2(view.k / fitK), 0) : 0;
        const lineW = net ? Math.min(1.4 + zoom * 0.35, 3) : 3;

        // 0. 運行圖目前的路線（沒有帶入成 path 時）：墊在線路底下的寬色帶，跟路徑（實線）區分
        if (current && !iso) {
            c.globalAlpha = 0.4;
            c.strokeStyle = C.path;
            c.lineWidth = lineW + 12;
            c.beginPath();
            current.chains.forEach(ids => strokeChain(ids.map(id => graph.nodes.get(id))));
            c.stroke();
            c.globalAlpha = 1;
        }

        // 1. 路網：segment 的 map_color [深色模式, 淺色模式] 是線色，map_style 是線條樣式。
        // 依 LINE_STYLES 的順序一種一種畫，後畫的在上面
        LINE_STYLES.forEach(style => graph.segments.forEach((nodes, k) => {
            const sg = graph.topology.segments[k];
            if ((sg.map_style || 'plain') !== style) return;
            // 等時圈：路網全部變灰，走得到的部分再另外上色
            const color = iso ? isoFaded() : sg.map_color ? sg.map_color[isDarkMode ? 0 : 1] || sg.map_color[0] : C.line;
            strokeStyled(c, style, lineW, color, iso ? { ...C, text: color } : C, () => strokeChain(nodes));
        }));
        if (iso) drawIso(lineW);

        // 1b. 轉乘連結（settings.map_transfers）：虛線
        c.setLineDash([4, 4]);
        c.strokeStyle = iso ? isoFaded() : C.dot;
        c.lineWidth = 2;
        c.beginPath();
        graph.nodes.forEach(n => n.edges.forEach(e => {
            if (!e.transfer || n.id > e.to) return;
            const m = graph.nodes.get(e.to);
            if (n.x === null || m.x === null) return;
            const [ax, ay] = toScreen(n), [bx, by] = toScreen(m);
            c.moveTo(ax, ay); c.lineTo(bx, by);
        }));
        c.stroke();
        c.setLineDash([]);

        // 2. 已選路徑
        const pathSet = new Set(iso ? [] : path);
        if (pathSet.size > 1) {
            c.strokeStyle = C.path;
            c.lineWidth = 6;
            c.beginPath();
            strokeChain(path.map(id => graph.nodes.get(id)));
            c.stroke();
        }

        // 3. 畫面內的車站
        const visible = [];
        graph.nodes.forEach(n => {
            if (n.x === null) return;
            const [sx, sy] = toScreen(n);
            if (sx < -20 || sx > W + 20 || sy < -20 || sy > H + 20) return;
            visible.push({ n, sx, sy, dot: !net && !iso || n.hop * view.k >= 7 });
        });
        const ends = iso ? [iso.origin, iso.focus].filter(Boolean) : path.length ? [path[0], path[path.length - 1]] : [];
        if (focus) ends.push(focus);

        // 4. 站名：起訖、滑鼠、路徑上的站、轉乘站、停靠次數多的站依序搶位置，撞到就不印
        const weights = (net ? net.weights : window.globalStationWeights) || {};
        const priority = (id, n) =>
            (ends.includes(id) || id === hovered ? 1e9 : 0) +
            (pathSet.has(id) ? 1e6 : 0) +
            (current?.ids.has(id) ? 5e5 : 0) +
            (n.segCount > 1 && !net ? 1e5 : 0) +
            (weights[String(id)] || 0);
        // 等時圈：min＝幾分鐘到，null＝還沒到（變淡，站名也讓到得了的先印）
        visible.forEach(v => {
            v.p = priority(v.n.id, v.n);
            v.min = iso ? isoMinutes(v.n.id) : null;
            v.faded = !!iso && v.min === null && v.p < 1e9;
        });
        const byPriority = [...visible].sort((a, b) => a.faded - b.faded || b.p - a.p);

        // 已占用的區域以網格索引，站數多時才不必逐一比對
        const CELL = 64, cells = new Map();
        const eachCell = (b, fn) => {
            for (let x = Math.floor(b.x / CELL); x <= Math.floor((b.x + b.w) / CELL); x++)
                for (let y = Math.floor(b.y / CELL); y <= Math.floor((b.y + b.h) / CELL); y++)
                    if (fn(x * 100003 + y)) return true;
            return false;
        };
        const occupy = (b) => eachCell(b, key => {
            if (cells.has(key)) cells.get(key).push(b); else cells.set(key, [b]);
            return false;
        });
        const overlaps = (b) => eachCell(b, key => (cells.get(key) || []).some(o =>
            b.x < o.x + o.w && b.x + b.w > o.x && b.y < o.y + o.h && b.y + b.h > o.y));

        const nationwide = net && zoom < 1.5;
        const gap = net ? Math.max(18 - zoom * 4, 0) : 0;   // 站名之間額外留白
        const minWeight = nationwide ? 1000 : 0;     // 全國視角只印新幹線站與有始發終到的站（權重見 tools/build_network.py）
        // 車站圓點也是障礙物：站名不能蓋到別站，擠不下就不印（放大後再顯示）。
        // 全國視角例外：圓點太密，會把名古屋這種大站的站名全擋掉
        if (!nationwide) visible.forEach(({ sx, sy, dot }) => { if (dot) occupy({ x: sx - 5, y: sy - 5, w: 10, h: 10 }); });
        const labels = [];
        const labeledAt = [];   // 同名且幾乎同位置的站（map_transfers 轉乘的兩個站 id）只印一次
        byPriority.forEach((v) => {
            const { n, sx, sy, p } = v;
            if (p < minWeight) return;
            if (labeledAt.some(l => l.name === n.name && Math.hypot(l.sx - sx, l.sy - sy) < 12)) return;
            const strong = p >= 1e9;
            const font = `${strong ? 'bold 16px' : '14px'} 'GlowSans', sans-serif`;
            const text = v.min ? `${n.name} ${v.min}分` : n.name;
            const key = (strong ? 'b:' : '') + text;
            let w = labelWidths.get(key);
            if (w === undefined) { c.font = font; w = c.measureText(text).width; labelWidths.set(key, w); }
            const h = strong ? 18 : 16;
            const right = { x: sx + 8, y: sy - h / 2, w, h };
            const left = { x: sx - 8 - w, y: sy - h / 2, w, h };
            const above = { x: sx - w / 2, y: sy - 8 - h, w, h };
            const below = { x: sx - w / 2, y: sy + 8, w, h };
            // 水平線上的站名放上下、其他放左右，避免壓在線上
            const options = n.horizontal ? [above, below, right, left] : [right, left, above, below];
            const box = options.find(b => !overlaps(b)) || (strong ? options[0] : null);
            if (!box) return;
            occupy({ x: box.x - gap, y: box.y - gap, w: w + gap * 2, h: h + gap * 2 });
            v.dot = true;       // 印了站名就一定要有圓點
            labeledAt.push({ name: n.name, sx, sy });
            labels.push({ name: text, font, x: box.x, y: box.y + h / 2, faded: v.faded });
        });

        // 5. 圓點
        shownIds = new Set();
        visible.forEach(({ n, sx, sy, dot, faded }) => {
            if (!dot) return;
            const dotColor = faded ? isoFaded() : C.dot;
            shownIds.add(n.id);
            const onPath = pathSet.has(n.id);
            const r = n.segCount > 1 ? 4 : 2.5;
            c.beginPath();
            c.arc(sx, sy, r, 0, Math.PI * 2);
            if (n.segCount > 1) {
                // 轉乘/分岔站：空心圓
                c.fillStyle = C.bg; c.fill();
                c.lineWidth = 1.5; c.strokeStyle = onPath ? C.path : dotColor; c.stroke();
            } else {
                c.fillStyle = onPath ? C.path : dotColor; c.fill();
            }
        });

        // 起訖站與滑鼠所在車站的標記
        [...new Set(ends)].forEach(id => {
            const n = graph.nodes.get(id);
            if (n.x === null) return;
            const [sx, sy] = toScreen(n);
            c.beginPath(); c.arc(sx, sy, 7, 0, Math.PI * 2);
            c.fillStyle = C.path; c.fill();
            c.lineWidth = 2; c.strokeStyle = C.halo; c.stroke();
        });
        if (hovered && graph.nodes.get(hovered).x !== null) {
            const [sx, sy] = toScreen(graph.nodes.get(hovered));
            c.beginPath(); c.arc(sx, sy, 9, 0, Math.PI * 2);
            c.lineWidth = 2; c.strokeStyle = C.text; c.stroke();
        }

        // 6. 站名文字
        c.textBaseline = 'middle';
        c.textAlign = 'left';
        c.lineWidth = 3;
        c.strokeStyle = C.halo;
        labels.forEach(({ name, font, x, y, faded }) => {
            c.font = font;
            c.fillStyle = faded ? (isDarkMode ? '#777777' : '#999999') : C.text;
            c.strokeText(name, x, y);
            c.fillText(name, x, y);
        });
    }

    const sub = (text) => {
        const e = document.createElement('span');
        e.className = 'sub';
        e.textContent = text;
        return e;
    };

    function updateSummary() {
        summaryEl.replaceChildren();
        if (iso) return updateIsoSummary();
        // 畫線途中不動版面：按鈕列出現會改變地圖高度，車站就從指標底下移開了
        if (gesture !== 'draw') modal.classList.toggle('browse', browsing() && (!!focus || !path.length));
        if (focus) return updateNetworkSummary();
        applyBtn.disabled = path.length < 2 || (!!pickCallback && isClosed());
        transferBtn.disabled = path.length < 2 || isClosed();
        if (!path.length) {
            if (current) summaryEl.append(`目前路線：${current.name}`, document.createElement('br'));
            summaryEl.append(sub(browsing() ? '點車站看經過的路線，或從車站拖曳選線' : '尚未選擇路徑'));
            return;
        }
        if (path.length === 1) {
            summaryEl.append(`起點：${nodeName(path[0])}`, document.createElement('br'), sub('拖曳或點選終點'));
            if (canIso()) {
                const btn = document.createElement('button');
                btn.className = 'pill-btn network-iso-btn';
                btn.textContent = '⏱️ 等時圈';
                btn.addEventListener('click', () => startIso(path[0]));
                summaryEl.append(btn);
            }
            return;
        }
        const segNames = [];
        pathToSlices().forEach(sl => {
            const name = graph.topology.segments.find(s => s.id === sl.id)?.name || sl.id;
            if (segNames[segNames.length - 1] !== name) segNames.push(name);
        });
        const title = document.createElement('b');
        title.textContent = isClosed()
            ? `${nodeName(path[0])} 起繞一圈（環狀）`
            : `${nodeName(path[0])} → ${nodeName(path[path.length - 1])}`;
        const stationCount = isClosed() ? path.length - 1 : path.length;
        summaryEl.append(title, document.createElement('br'),
            sub(`${pathKm().toFixed(1)} km · ${stationCount} 站 · 經 ${segNames.join('、')}`));
        if (options.length > 1) {
            const row = document.createElement('div');
            row.className = 'network-lines';
            row.append(sub('走法'));
            options.forEach(o => {
                const btn = document.createElement('button');
                btn.className = 'pill-btn';
                btn.classList.toggle('active', o.ids.length === path.length && o.ids.every((id, n) => id === path[n]));
                btn.textContent = `${o.label}　${Math.round(o.km)} km`;
                btn.title = o.title;
                btn.addEventListener('click', () => {
                    path = o.ids.slice();
                    updateSummary();
                    requestDraw();
                });
                row.append(btn);
            });
            summaryEl.append(row);
        }
    }

    // ---------- 互動 ----------
    const localPos = (e) => {
        const r = mapCanvas.getBoundingClientRect();
        return { x: e.clientX - r.left, y: e.clientY - r.top };
    };

    function beginDrawAt(id) {
        if (net && path.length) {
            // 按到路徑兩端的轉乘鄰站，等於按到端點本身
            const end = [path[path.length - 1], path[0]].find(x => sameSpot(id, x));
            if (end) id = end;
        }
        if (path.length === 1 && id !== path[0]) {
            startVias();
            extendTo(id);            // 先點起點、再點終點
            return;
        }
        // 按到終點就從終點接著拖（環狀時只能拖回上一站解開）
        if (id !== path[path.length - 1]) {
            if (id === path[0]) path.reverse();      // 從起點接著拖：反轉後起點變終點
            else path = [id];                        // 從別的車站開始新的路徑
        }
        startVias();
    }

    const TAP_SLOP = 6;   // px，手指微晃不算拖曳

    // 按在車站上開始移動：畫線。全國路網圖車站密，離圓點有點距離就當成要平移地圖
    function startDrag(e) {
        const n = graph.nodes.get(pressHit), [sx, sy] = toScreen(n);
        const isEnd = path.length > 1 && [path[0], path[path.length - 1]].some(id => sameSpot(id, pressHit));
        if (iso || net && !isEnd && Math.hypot(sx - tapStart.x, sy - tapStart.y) > (e.pointerType === 'touch' ? 14 : 9)) {
            gesture = 'pan';
            hovered = null;
            mapCanvas.style.cursor = 'grabbing';
        } else {
            gesture = 'draw';
            footerEl.style.minHeight = `${footerEl.offsetHeight}px`;
            focus = null;
            options = [];
            beginDrawAt(pressHit);
            updateSummary();
        }
        tapStart = null;
    }

    function finishDraw() {
        gesture = null;
        footerEl.style.minHeight = '';
        if (browsing() && path.length === 1) path = [];   // 拖回起點 = 取消
        findOptions();
        updateSummary();
    }

    function tapStation(id) {
        if (iso) {
            iso.focus = id;
            return updateSummary();
        }
        if (browsing() && (path.length !== 1 || path[0] === id)) {
            focus = id;
            if (path.length === 1) path = [];
        } else {
            focus = null;
            beginDrawAt(id);         // 先點起點、再點終點
            findOptions();
        }
        updateSummary();
    }

    function tapBlank() {
        if (iso) iso.focus = null;
        else if (!browsing()) return;
        else if (focus) focus = null;
        else if (path.length === 1) path = [];
        updateSummary();
    }

    mapCanvas.addEventListener('pointerdown', (e) => {
        if (!graph) return;
        mapCanvas.setPointerCapture(e.pointerId);
        const pos = localPos(e);
        pointers.set(e.pointerId, pos);
        if (pointers.size === 2) {
            const [a, b] = [...pointers.values()];
            tapStart = null;
            if (gesture === 'draw') finishDraw();
            gesture = 'pinch';
            if (iso) iso.follow = false;      // 自己調過視角，拉時間時就不再自動拉遠
            pinchPrev = { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
            return;
        }
        if (pointers.size > 2) return;
        // 按在車站上先不決定：放開 = 點選，移動 = 畫線
        pressHit = hitTestPress(pos.x, pos.y, e.pointerType);
        tapStart = pos;
        gesture = pressHit ? 'press' : 'pan';
        if (pressHit) hovered = pressHit;
        else mapCanvas.style.cursor = 'grabbing';
        lastPos = pos;
        requestDraw();
    });

    mapCanvas.addEventListener('pointermove', (e) => {
        if (!graph) return;
        const pos = localPos(e);
        if (pointers.has(e.pointerId)) pointers.set(e.pointerId, pos);

        if (tapStart && (gesture === 'press' || gesture === 'pan')) {
            if (Math.hypot(pos.x - tapStart.x, pos.y - tapStart.y) < TAP_SLOP) return;
            if (gesture === 'press') startDrag(e);
            if (iso) iso.follow = false;
            tapStart = null;
        }

        if (gesture === 'pinch' && pointers.size === 2) {
            const [a, b] = [...pointers.values()];
            const cur = { d: Math.hypot(a.x - b.x, a.y - b.y), x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
            view.tx += cur.x - pinchPrev.x;
            view.ty += cur.y - pinchPrev.y;
            if (pinchPrev.d > 0) zoomAt(cur.x, cur.y, cur.d / pinchPrev.d);
            pinchPrev = cur;
        } else if (gesture === 'pan' && lastPos) {
            view.tx += pos.x - lastPos.x;
            view.ty += pos.y - lastPos.y;
        } else if (gesture === 'draw') {
            drawPos = pos;
            drawPointerType = e.pointerType;
            extendAtPointer();
            if (!edgeRaf) edgeRaf = requestAnimationFrame(edgeScrollTick);
        } else if (!gesture) {
            const hit = hitTestPress(pos.x, pos.y, e.pointerType);
            if (hit === hovered) return;
            hovered = hit;
            mapCanvas.style.cursor = hit ? 'pointer' : 'grab';
        }
        lastPos = pos;
        requestDraw();
    });

    // 畫線時指標靠近（或超出）地圖邊緣：地圖往那個方向自動捲動，路徑跟著延伸。
    // 放大後才能精準選站，否則拖到畫面邊緣就畫不下去了
    // 拖出地圖外時越遠捲越快，方便一路拖到很遠的車站
    const EDGE_ZONE = 64, EDGE_SPEED = 12, EDGE_MAX_SPEED = 40, EDGE_INSET = 6;   // px
    let edgeRaf = 0, drawPos = null, drawPointerType = 'mouse';

    // 離邊緣 d px（負值 = 已超出地圖）時的捲動速度
    const edgeSpeed = (d) =>
        d >= EDGE_ZONE ? 0 :
        d >= 0 ? EDGE_SPEED * (1 - d / EDGE_ZONE) :
        Math.min(EDGE_SPEED - d * 0.3, EDGE_MAX_SPEED);

    // 以指標位置延伸路徑；指標在地圖外時改用貼著邊緣的位置，捲進來的車站才接得上
    function extendAtPointer() {
        const W = mapCanvas.clientWidth, H = mapCanvas.clientHeight;
        const x = Math.min(Math.max(drawPos.x, EDGE_INSET), W - EDGE_INSET);
        const y = Math.min(Math.max(drawPos.y, EDGE_INSET), H - EDGE_INSET);
        const hit = hitTest(x, y, drawPointerType);
        if (!hit) return;
        hovered = hit;
        if (extendTo(hit, { x, y })) updateSummary();
    }

    function edgeScrollTick() {
        edgeRaf = 0;
        if (gesture !== 'draw' || !drawPos || !view) return;
        const W = mapCanvas.clientWidth, H = mapCanvas.clientHeight;
        let vx = edgeSpeed(drawPos.x) - edgeSpeed(W - drawPos.x);
        let vy = edgeSpeed(drawPos.y) - edgeSpeed(H - drawPos.y);
        // 路網那一側的盡頭已經進到畫面內就不再捲，免得整張圖被捲出畫面
        const b = graph.bounds, m = EDGE_ZONE;
        if (vx > 0) vx = Math.min(vx, Math.max(m - (b.minX * view.k + view.tx), 0));
        if (vx < 0) vx = Math.max(vx, Math.min(W - m - (b.maxX * view.k + view.tx), 0));
        if (vy > 0) vy = Math.min(vy, Math.max(m - (b.minY * view.k + view.ty), 0));
        if (vy < 0) vy = Math.max(vy, Math.min(H - m - (b.maxY * view.k + view.ty), 0));
        if (!vx && !vy) return;
        view.tx += vx;
        view.ty += vy;
        extendAtPointer();
        draw();
        edgeRaf = requestAnimationFrame(edgeScrollTick);
    }

    const endPointer = (e) => {
        pointers.delete(e.pointerId);
        if (edgeRaf && pointers.size === 0) { cancelAnimationFrame(edgeRaf); edgeRaf = 0; drawPos = null; }
        if (pointers.size === 1 && gesture === 'pinch') {
            gesture = 'pan';
            lastPos = [...pointers.values()][0];
        } else if (pointers.size === 0) {
            if (gesture === 'draw') finishDraw();
            else if (tapStart && e.type === 'pointerup') {
                if (gesture === 'press') tapStation(pressHit);
                else tapBlank();
            }
            tapStart = null;
            gesture = null;
            lastPos = null;
            if (e.pointerType === 'touch') hovered = null;
            mapCanvas.style.cursor = hovered ? 'pointer' : 'grab';
            requestDraw();
        }
    };
    mapCanvas.addEventListener('pointerup', endPointer);
    mapCanvas.addEventListener('pointercancel', endPointer);
    mapCanvas.addEventListener('pointerleave', () => {
        if (!gesture && hovered) { hovered = null; requestDraw(); }
    });

    mapCanvas.addEventListener('wheel', (e) => {
        if (!view) return;
        e.preventDefault();
        const pos = localPos(e);
        if (iso) iso.follow = false;
        zoomAt(pos.x, pos.y, Math.exp(-e.deltaY * 0.0015));
        requestDraw();
    }, { passive: false });

    // ---------- 開關與套用 ----------
    // 運行圖目前的 view（預設或自訂路線）經過的車站；在首頁時沒有
    function currentRoute() {
        const preset = settings?.view_presets?.[currentRouteView];
        if (!preset || !topology || document.getElementById('landing-page').style.display !== 'none') return null;
        // 全國路網圖的站 id 有系統前綴；臨時組合的系統本來就有
        const prefix = net && !settings.network_country ? `${currentSystemPath.split('/').filter(Boolean).pop()}/` : '';
        const chains = getProcessedSegments(preset.lines || [], topology)
            .map(d => d.stations.map(st => prefix + st.id).filter(id => graph.nodes.has(id)))
            .filter(ids => ids.length > 1);
        return chains.length ? { name: preset.name || currentRouteView, chains, ids: new Set(chains.flat()) } : null;
    }

    const pathKey = () => path.join('\n');

    // 各段頭尾相接成一條路徑；有支線、中間斷開或重複經過同一站（6 字形）的不能當成選線的路徑，傳回 null
    function joinChains(chains) {
        const ids = chains.flat().filter((id, n, all) => id !== all[n - 1]);
        const linked = ids.every((id, n) => !n || graph.nodes.get(ids[n - 1]).edges.some(e => e.to === id));
        const closed = ids.length > 3 && ids[0] === ids[ids.length - 1];
        return linked && new Set(ids).size === ids.length - (closed ? 1 : 0) ? ids : null;
    }

    // 打開時把運行圖目前的路線帶入成 path，可以直接從兩端延伸；使用者畫到一半、還沒套用的路徑不動
    function seedPath() {
        current = currentRoute();
        seeded = '';
        if (!current || pickCallback || (path.length && pathKey() !== synced)) return;
        const ids = joinChains(current.chains);
        if (ids) {
            path = ids;
            synced = seeded = pathKey();
        } else if (currentRouteView !== CUSTOM_VIEW_KEY) {
            path = [];
        }
        if (path.length) current = null;
    }

    function open() {
        if (!geo || !activeTopology()) return;
        if (!graph || graph.topology !== activeTopology()) {
            graph = buildGraph();
            applyPositions();
            view = null;
            path = [];
        }
        seedPath();
        syncModeButtons();
        modal.style.display = 'flex';
        resizeCanvas();
        if (!view) fitView();
        findOptions();
        updateSummary();
        draw();
    }

    function close(picked = null) {
        modal.style.display = 'none';
        pointers.clear();
        gesture = null;
        hovered = null;
        tapStart = null;
        focus = null;
        options = [];
        stopIso();
        footerEl.style.minHeight = '';
        const done = pickCallback;
        if (net || saved) leaveNetwork();
        if (done) {
            setPickMode(null);
            path = [];
            done(picked);
        }
    }

    function setPickMode(callback) {
        pickCallback = callback;
        titleEl.textContent = callback ? '選擇起訖站' : '路網圖選線';
        hintEl.textContent = callback ? PICK_HINT : defaultHint;
        applyBtn.textContent = callback ? '帶入轉乘查詢' : '顯示運行圖';
    }

    // 供轉乘查詢在地圖上選起訖站
    function pick(callback) {
        if (!geo || !topology) return callback(null);
        setPickMode(callback);
        path = [];
        open();
    }

    function apply() {
        if (iso || focus || path.length < 2) return;
        const closed = isClosed();
        if (pickCallback) {
            if (!closed) close([String(path[0]), String(path[path.length - 1])]);
            return;
        }
        if (seeded && pathKey() === seeded) return close();     // 就是運行圖現在的路線
        synced = pathKey();
        if (net) return applyNetworkPath();
        const from = nodeName(path[0]), to = nodeName(path[path.length - 1]);
        settings.view_presets[CUSTOM_VIEW_KEY] = {
            name: closed ? `🗺️ 自訂環線（${from} 起）` : `🗺️ 自訂：${from} → ${to}`,
            lines: pathToSlices(),
            view_type: closed ? 'CIRCULAR' : 'LINEAR',
            button_color: ['#FFB300', '#F57F17'],
        };
        close();
        buildRouteSelector();
        handleRouteSwitch(CUSTOM_VIEW_KEY, true);
    }

    // ---------- 全國路網圖 ----------
    // 各系統的拓樸與座標直接讀自己的檔案；network.json 只提供線色、轉乘站、車站重要度
    async function fetchNetwork(country) {
        const get = async (url) => {
            const res = await fetchFile(url, { cache: 'no-cache' });
            if (!res.ok) throw new Error(`${url} ${res.status}`);
            return res.json();
        };
        const names = new Map((country.groups || [country]).flatMap(g => g.systems || [])
            .map(sys => [`data/${country.id}/${sys.id}/`, sys.chinese_name]));
        const index = await get(country.network.path);
        const geoFiles = new Map();   // 多個系統可能共用同一個座標檔
        index.members.forEach(m => { if (!geoFiles.has(m.geo)) geoFiles.set(m.geo, get(m.geo)); });
        const failed = [];
        const parts = await Promise.all(index.members.map(async m => {
            try {
                const [topo, g] = await Promise.all([get(`${m.path}json/topology.json`), geoFiles.get(m.geo)]);
                return { m, topo, g };
            } catch (e) {
                console.warn('路網圖成員載入失敗', m.path, e);
                failed.push(names.get(m.path) || m.path);
                return null;
            }
        }));

        const segments = [], coords = { ...index.geo_extra };
        parts.filter(Boolean).forEach(({ m, topo, g }) => {
            const key = m.path.split('/').filter(Boolean).pop();
            topo.segments.forEach(seg => segments.push({
                id: `${key}/${seg.id}`, name: seg.name,
                member: { path: m.path, name: names.get(m.path) || key, color: m.color },
                segId: seg.id, map_style: m.segment_styles?.[seg.id] || m.style,
                // line_colors：各路線用拓樸裡自己的線色（地鐵），否則整家公司同一色
                map_color: (m.line_colors && seg.map_color) || m.color,
                // 不同公司的站碼會重複（叡山與近鉄都有 E01），一律加上系統前綴
                stations: seg.stations.map(st => {
                    const id = `${key}/${st.id}`;
                    if (g.stations[st.id]) coords[id] = g.stations[st.id];
                    return { id, rawId: st.id, name: index.names?.[id] || st.name, km: st.km };
                }),
            }));
        });
        // 每日一檔的系統：各家都有班表的日期才能選，免得少了一家卻看不出來
        const dates = index.limited_dates ? (await Promise.all(index.members.filter(m => m.dated).map(m => get(`${m.path}json/available_dates.json`))))
            .reduce((all, list) => all.filter(d => list.includes(d))) : null;
        const at = new Map();         // 站 id → 經過的 [{ seg, rawId }]
        segments.forEach(seg => seg.stations.forEach(st => {
            if (!at.has(st.id)) at.set(st.id, []);
            if (!at.get(st.id).some(x => x.seg === seg)) at.get(st.id).push({ seg, rawId: st.rawId });
        }));
        return { topology: { segments }, transfers: index.transfers, weights: index.weights, detour: index.detour, line_kinds: index.line_kinds,
            scope: country.id, timezone_offset: index.timezone_offset, transfer_filters: index.transfer_filters,
            holiday_calendar: index.holiday_calendar, through: index.through, transfer_walk: index.transfer_walk,
            names: index.names, dates, coords, at, failed, state: null };
    }

    // 全國查詢的預設日期：當地的今天；沒有班表就取之後最近的一天
    function today(net) {
        const day = new Date(Date.now() + net.timezone_offset * 3600000).toISOString().slice(0, 10);
        return !net.dates || net.dates.includes(day) ? day : net.dates.find(d => d > day) || net.dates[net.dates.length - 1];
    }

    async function getNetwork(country) {
        const url = country.network.path;
        const data = netCache.get(url) || await fetchNetwork(country);
        if (!data.failed.length) netCache.set(url, data);
        return data;
    }

    // onPick：只選起訖站（轉乘查詢用），完成時收到 [起站, 迄站]，取消時收到 null
    // isoState：打開後直接畫這個等時圈（isoState()，上一頁／下一頁用）
    async function openNetwork(country, onPick = null, isoState = null) {
        const token = ++netToken;
        netCountry = country;
        if (onPick) setPickMode(onPick);
        saved = saved || { geo, schematic, schematicBends, mode, graph, view, fitK, path };
        geo = null; schematic = null; graph = null; view = null; path = []; mode = 'geo';
        if (!onPick) titleEl.textContent = country.network.name;
        hintEl.textContent = '路網圖載入中…';
        modal.classList.add('network');
        modal.classList.toggle('picking', !!onPick);
        modal.style.display = 'flex';
        syncModeButtons();
        summaryEl.replaceChildren();
        mapCtx.clearRect(0, 0, mapCanvas.width, mapCanvas.height);
        try {
            const data = await getNetwork(country);
            if (token !== netToken) return;      // 載入途中已關閉
            net = data;
        } catch (e) {
            console.error('全國路網圖載入失敗', e);
            if (token === netToken) hintEl.textContent = '路網圖載入失敗，請檢查網路後再開一次';
            return;
        }
        geo = net.coords;
        buildLegend();
        if (net.state) ({ graph, view, fitK, path } = net.state);   // 再次開啟時停在上次看的地方
        if (onPick) path = [];
        hintEl.textContent = (onPick ? PICK_HINT : NET_HINT) + (net.failed.length ? `（未能載入：${net.failed.join('、')}）` : '');
        open();
        if (isoState) startIso([].concat(isoState.origin).find(id => graph.nodes.has(id)), isoState);
    }

    const NET_HINT = '點車站看經過的路線，或畫出從那裡出發的等時圈；從車站按住拖曳選線，可以跨公司。拖曳空白處或雙指移動地圖，滾輪或雙指縮放，放大會顯示更多車站';
    const PICK_HINT = '先點起站、再點迄站；路線由轉乘查詢決定，不必畫出路徑';

    // 選好的路徑 → 運行圖。只經過一家公司就開那家的系統；跨公司則臨時組合成一個系統（settings.compose）
    async function applyNetworkPath() {
        const country = netCountry, closed = isClosed();
        const slices = pathToSlices();
        if (!slices.length) return;
        const segById = new Map(net.topology.segments.map(s => [s.id, s]));
        const memberOf = (sl) => segById.get(sl.id).member;
        const from = nodeName(path[0]), to = nodeName(path[path.length - 1]);
        const preset = {
            name: closed ? `🗺️ 自訂環線（${from} 起）` : `🗺️ 自訂：${from} → ${to}`,
            lines: slices,
            view_type: closed ? 'CIRCULAR' : 'LINEAR',
            button_color: ['#FFB300', '#F57F17'],
        };
        const members = [...new Set(slices.map(memberOf))];

        if (new Set(members.map(m => m.path)).size === 1) {
            const systemPath = members[0].path;
            preset.lines = slices.map(sl => ({ ...sl, id: segById.get(sl.id).segId }));
            close();
            await enterSystem(systemPath);
            if (currentSystemPath !== systemPath) return;
            settings.view_presets[CUSTOM_VIEW_KEY] = preset;
            buildRouteSelector();
            handleRouteSwitch(CUSTOM_VIEW_KEY, true);
            return;
        }

        balanceScales(slices, net.topology.segments);
        const { given } = composeAlong(net, country, path, slices, preset, `${from} → ${to}`);
        close();
        netCountry = country;
        await enterSystem(`data/${country.id}/`, given);
    }

    // 全國路網圖的車站：id → { id, name, lines, group }，group = 算同一站的站
    function stationIndex(net) {
        if (net.stations) return net.stations;
        const stations = new Map();
        net.at.forEach((lines, id) => stations.set(id, {
            id, name: lines[0].seg.stations.find(st => st.id === id).name,
            member: lines[0].seg.member, lines: lines.map(l => l.seg.name), group: [id],
        }));
        net.transfers.forEach(([a, b, kind]) => {
            const x = stations.get(a), y = stations.get(b);
            if (kind === 'walk' || !x || !y || x.group === y.group) return;
            const group = x.group.concat(y.group);
            group.forEach(id => { stations.get(id).group = group; });
        });
        return (net.stations = stations);
    }

    // 沿途車站 path（含通過站）＋切片 slices → 只含這條路徑所需公司與路段的臨時組合系統
    function composeAlong(net, country, path, slices, preset, title) {
        const stations = stationIndex(net);
        const segById = new Map(net.topology.segments.map(s => [s.id, s]));
        const memberOf = (sl) => segById.get(sl.id).member;
        const byPath = new Map(slices.map(memberOf).map(m => [m.path, m]));

        // 換公司的地方若是同名站（米原、児島、東京），兩邊併成同一站，軸線與直通車才接得起來
        const links = {};
        const root = (id) => { while (links[id]) id = links[id]; return id; };
        for (let i = 1; i < path.length; i++) {
            const p = stations.get(path[i - 1]), q = stations.get(path[i]);
            if (p === q || p.group !== q.group || p.name !== q.name) continue;
            const a = root(p.id), b = root(q.id);
            if (a !== b) links[b] = a;
        }
        Object.keys(links).forEach(id => { links[id] = root(id); });
        const linked = (id) => links[id] || id;

        // 各公司只取跟路徑共用兩站以上的路段：並行路段（山手線與東北本線）的車也畫得出來，其餘不必處理
        const onPath = new Set(path);
        const kept = net.topology.segments.filter(s => byPath.has(s.member.path) &&
            new Set(s.stations.filter(st => onPath.has(st.id)).map(st => st.id)).size >= 2);
        const keptIds = new Set(kept.flatMap(s => s.stations.map(st => st.id)));
        const km = (m) => slices.filter(sl => memberOf(sl).path === m)
            .reduce((sum, sl) => sum + Math.abs(segById.get(sl.id).stations[sl.to].km - segById.get(sl.id).stations[sl.from].km), 0);
        const main = [...byPath.keys()].reduce((a, b) => (km(b) > km(a) ? b : a));

        const view_presets = { [CUSTOM_VIEW_KEY]: preset };
        kept.forEach(s => {
            view_presets[s.id] = { name: `${s.member.name} ${s.name}`, lines: [s.id], view_type: 'LINEAR',
                button_color: s.member.color || ['#B0BEC5', '#455A64'] };
        });
        const given = {
            system_id: 'custom_path',
            system_name: title,
            network_country: country,                 // 轉乘查詢改用全國查詢
            data_fetch_strategy: 'WEEKEND_FILE',
            calendar_type: 'WEEKDAY_BITMAP',
            holiday_calendar: net.holiday_calendar,   // 沒有月曆的私鐵依此判斷平日／土休日
            available_dates: net.dates, station_names: net.names, through: net.through, transfer_walk: net.transfer_walk,
            prefix_ids: true,
            compose: [...byPath.keys()].map(p => ({ path: p, segments: kept.filter(s => s.member.path === p).map(s => s.segId) })),
            compose_main: main,      // 時間軸比例、時區、假日清單沿用里程最長的那家
            station_links: links,
            map_transfers: net.transfers.filter(([a, b]) => keptIds.has(a) && keptIds.has(b) && linked(a) !== linked(b))
                .map(([a, b, ...kind]) => [linked(a), linked(b), ...kind]),
            view_presets,
        };
        return { given, linked };
    }

    function leaveNetwork() {
        netToken++;
        if (net) net.state = { graph, view, fitK, path };
        net = null;
        ({ geo, schematic, schematicBends, mode, graph, view, fitK, path } = saved);
        saved = null;
        modal.classList.remove('network', 'browse', 'picking');
        setPickMode(null);
    }

    // 點選的車站（含可轉乘的鄰站）：依公司列出路線，點路線開啟該系統的運行圖
    function updateNetworkSummary() {
        const group = [focus];
        for (let i = 0; i < group.length; i++)
            graph.nodes.get(group[i]).edges.forEach(e => { if (e.transfer && !group.includes(e.to)) group.push(e.to); });
        const title = document.createElement('b');
        title.textContent = nodeName(focus);
        const head = document.createElement('div');
        head.className = 'network-lines';
        const action = (text, onClick) => {
            const btn = document.createElement('button');
            btn.className = 'pill-btn';
            btn.textContent = text;
            btn.addEventListener('click', () => { onClick(); focus = null; updateSummary(); requestDraw(); });
            head.append(btn);
        };
        head.append(title);
        action('從這站出發', () => { path = [focus]; options = []; });   // 接著點終點：距離遠時不必一路拖過去
        action('⏱️ 等時圈', () => startIso(focus));
        if (path.length > 1) action('回到已選路徑', () => {});
        summaryEl.append(head);
        group.forEach(id => {
            const lines = net.at.get(id);
            const member = lines[0].seg.member;
            const row = document.createElement('div');
            row.className = 'network-lines';
            const label = sub(member.name + (nodeName(id) !== nodeName(focus) ? `（${nodeName(id)}）` : ''));
            const dot = document.createElement('i');
            const paint = (el, color) => { el.style.background = color ? color[isDarkMode ? 0 : 1] : 'var(--panel-text-main)'; };
            paint(dot, member.color);
            label.prepend(dot);
            row.append(label);
            lines.forEach(({ seg, rawId }) => {
                const btn = document.createElement('button');
                btn.className = 'pill-btn';
                btn.textContent = seg.name;
                if (seg.map_color !== member.color) {   // 有自己的線色
                    const mark = document.createElement('i');
                    paint(mark, seg.map_color);
                    btn.prepend(mark);
                }
                btn.title = `開啟 ${member.name} 的運行圖`;
                btn.addEventListener('click', () => openLine(member.path, seg.segId, rawId));
                row.append(btn);
            });
            summaryEl.append(row);
        });
    }

    // ---------- 等時圈 ----------
    // 從一站出發，各站最早幾分鐘到（transfer_worker.js 依當天班表算，含等車與轉乘）。
    // 一次算到 ISO_MAX，拉桿只決定畫到第幾分鐘，所以拖曳時路線會跟著往外長
    const ISO_MAX = 480;
    const ISO_TICKS = [30, 60, 120, 240, ISO_MAX];
    // 由近到遠的漸層，這幾色在拉桿上等距：色相不同才分得清楚，與底色的對比也依序遞減（色弱時靠明暗分辨）
    const ISO_COLORS = { light: ['#4a148c', '#a3187a', '#d63a3a', '#e67a10', '#dba400'],
                         dark: ['#fff0a0', '#ffb52e', '#f2664f', '#b8409a', '#6a41b5'] };
    const isoColors = () => ISO_COLORS[isDarkMode ? 'dark' : 'light'];
    const isoFaded = () => (isDarkMode ? '#383838' : '#DADADA');       // 還沒到的路線與車站
    // 拉桿的刻度是時間的平方根：前一小時佔三分之一，短時間才拉得準
    const ISO_STEPS = 220;
    const isoToStep = (min) => Math.round(Math.sqrt(min / ISO_MAX) * ISO_STEPS);
    // 漸層切成這麼多階來畫（在拉桿上等寬），每階的時間上限與顏色
    const ISO_BANDS = Array.from({ length: 64 }, (_, i) => ((i + 1) / 64) ** 2 * ISO_MAX);
    function isoBandColors() {
        const stops = isoColors().map(hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)));
        return ISO_BANDS.map((_, band) => {
            const x = (band + 0.5) / ISO_BANDS.length * (stops.length - 1), i = Math.floor(x);
            return `rgb(${stops[i].map((v, k) => Math.round(v + (stops[i + 1][k] - v) * (x - i))).join(', ')})`;
        });
    }
    const isoFromStep = (step) => {
        const min = (step / ISO_STEPS) ** 2 * ISO_MAX;
        return min < 60 ? Math.round(min) : Math.round(min / 5) * 5;
    };
    const isoInput = (name) => isoEl.querySelector(`[name="${name}"]`);
    const isoSpan = (min) => (min < 60 ? `${min} 分` : `${Math.floor(min / 60)} 小時${min % 60 ? ` ${min % 60} 分` : ''}`);

    // 組合系統（北陸）的成員與境界站另有設定，請改用全國路網圖
    const canIso = () => !pickCallback && !!geo && (!!net || !settings.compose);

    // 只看目前系統時，查詢用的設定（全國路網圖則是 net 本身）。背景程式的站 id 都有系統前綴
    const isoPrefix = () => (net ? '' : `${currentSystemPath.split('/').filter(Boolean).pop()}/`);
    function isoSource() {
        if (net) return net;
        const country = networkCountries.find(c => currentSystemPath.includes(`data/${c.id}/`));
        const key = isoPrefix();
        return { system: currentSystemPath, transfer_filters: [],
                 transfers: (settings.map_transfers || []).map(([a, b, ...kind]) => [key + a, key + b, ...kind]),
                 // 平日／土休日兩份班表的系統沒有自己的假日清單，用全國的
                 holiday_calendar: settings.holiday_calendar || (country && settings.data_fetch_strategy === 'WEEKEND_FILE' ? `data/${country.id}/holidays.json` : null) };
    }
    // 只有部分日期有班表的系統（台鐵、荷蘭…）：可以選的日期；null＝不限
    const isoDates = () => (net ? net.dates : ['DAILY_FILE', 'SINGLE_FILE'].includes(settings.data_fetch_strategy) && availableDates.length ? availableDates : null);

    function startIso(origin, given = null) {
        if (!canIso() || !graph.nodes.has(origin)) return;
        if (!iso) {
            const offset = (net || settings).timezone_offset, now = getCurrentSystemMinutes(offset);
            iso = { date: net ? today(net) : /^\d{4}-/.test(currentDate) ? currentDate : systemToday(),
                    time: now < 300 || now >= 1320 ? 480 : now,   // 深夜快沒車了，改看早上 8 點
                    limit: 60 };
        }
        const { date, time, limit } = { ...iso, ...given };
        iso = { origin, date, time, limit, focus: null, reached: null, follow: true, message: '' };
        const dates = isoDates();
        isoInput('date').min = dates ? dates[0] : '';
        isoInput('date').max = dates ? dates[dates.length - 1] : '';
        isoInput('date').value = date;
        isoInput('time').value = formatTimeDisplay(time);
        syncIsoSlider();
        modal.classList.add('iso');
        hintEl.textContent = '拉動下方的時間，看路線從起站往外長到哪裡（含等車與轉乘）。點其他車站看怎麼去';
        askIso();
    }

    function stopIso() {
        if (!iso) return;
        iso = null;
        isoToken++;
        modal.classList.remove('iso');
        hintEl.textContent = net ? NET_HINT : defaultHint;
    }

    function askIso() {
        const asked = iso;
        Object.assign(asked, { reached: null, message: '計算中…' });
        const dates = isoDates(), token = ++isoToken;
        if (dates && !dates.includes(asked.date))
            asked.message = `這天沒有班表（收錄 ${dates[0]} ～ ${dates[dates.length - 1]}）`;
        else loadIso(asked, token);
        updateSummary();
        requestDraw();
        ViewHistory.note();
    }

    function loadIso(asked, token) {
        const prefix = isoPrefix(), strip = (id) => id && id.slice(prefix.length);
        TransferUI.reach(isoSource(), prefix + asked.origin, { ...asked, limit: ISO_MAX }, (data) => {
            if (token !== isoToken) return;
            asked.message = data.progress || (data.error ? '時刻表載入失敗，請檢查網路後再試一次' : '');
            if (data.stations) {
                asked.reached = new Map(data.stations.map(s =>
                    [strip(s.id), { ...s, walk: strip(s.walk), board: strip(s.board), src: strip(s.src) }]));
                asked.hops = data.hops.map(([a, b, seg, dep, arr]) => [strip(a), strip(b), strip(seg), dep - asked.time, arr - asked.time]);
                asked.failed = data.failed.map(path => !net ? '部分日期的班表' : net.topology.segments.find(s => s.member.path === path).member.name);
                // 同一站的各家公司只算一次，記最早到的時刻
                const spots = new Map();
                asked.reached.forEach((r, id) => {
                    const spot = net ? stationIndex(net).get(id).group[0] : spotOf(id).sort()[0], old = spots.get(spot);
                    if (!old || r.arr - asked.time < old.min) spots.set(spot, { id, min: r.arr - asked.time });
                });
                asked.spots = [...spots.values()].sort((a, b) => a.min - b.min);
                buildIsoPieces();
                fitIso();
                if (!data.stations.some(s => s.board)) asked.message = '這段時間內沒有搭得到的車';
            }
            updateSummary();
            requestDraw();
        });
    }

    // 停車區間 → 沿途經過的站（含通過站）。跨路段的才需要找路
    function isoStations(a, b, segId, cache) {
        const key = `${a}|${b}|${segId}`;
        if (cache.has(key)) return cache.get(key);
        const seg = graph.isoSegs.get(segId);
        let ids = null;
        if (seg) {
            // 環狀線的頭尾是同一站，取較近的那個走法
            const at = (id) => seg.flatMap((n, i) => (n.id === id ? [i] : []));
            let best = null;
            at(a).forEach(i => at(b).forEach(j => { if (!best || Math.abs(i - j) < Math.abs(best[0] - best[1])) best = [i, j]; }));
            if (best) {
                const [i, j] = best;
                ids = seg.slice(Math.min(i, j), Math.max(i, j) + 1).map(n => n.id);
                if (i > j) ids.reverse();
            }
        }
        // 直通車在公司交界站換站 id（同一站，不必畫）；不停交界站的特急則要穿過那裡找路
        if (!ids && !spotOf(a).includes(b))
            ids = shortestPath(a, b, null, (e) => (!e.transfer ? e.km : e.walk ? Infinity : 8))?.ids || null;
        cache.set(key, ids);
        return ids;
    }

    // 把跑過的區間拆到每一小段軌道，記下兩個方向各自最早何時走到，
    // 再依顏色切開，iso.pieces[第幾階]：{ a, b, x0, x1, t0, t1 }＝從 a 往 b，第 t0 分在 x0、第 t1 分到 x1（0～1）
    function buildIsoPieces() {
        if (!graph.isoSegs) graph.isoSegs = new Map(graph.topology.segments.map((s, k) => [s.id, graph.segments[k]]));
        const tracks = new Map(), cache = new Map();
        iso.hops.forEach(([from, to, segId, dep, arr]) => {
            const ids = isoStations(from, to, segId, cache);
            if (!ids) return;
            // 通過站的時刻按里程分配；沒有座標的站跳過，連到下一站
            const at = [0];
            for (let i = 1; i < ids.length; i++) at.push(at[i - 1] + hopKm(ids[i - 1], ids[i]));
            const total = at[at.length - 1] || 1;
            let last = -1;
            ids.forEach((id, i) => {
                if (graph.nodes.get(id).x === null) return;
                if (last >= 0) {
                    const a = ids[last], b = id, flip = a > b, key = flip ? `${b}|${a}` : `${a}|${b}`;
                    let track = tracks.get(key);
                    if (!track) tracks.set(key, track = { a: flip ? b : a, b: flip ? a : b, fwd: null, back: null });
                    const run = [dep + (arr - dep) * at[last] / total, dep + (arr - dep) * at[i] / total];
                    const way = flip ? 'back' : 'fwd';
                    if (!track[way] || run[1] < track[way][1]) track[way] = run;
                }
                last = i;
            });
        });

        iso.pieces = ISO_BANDS.map(() => []);
        const cut = (a, b, [t0, t1], until) => {        // 從 a 走到全長的 until 為止，跨過顏色分界就切開
            if (until <= 0) return;
            const span = Math.max(t1 - t0, 0.01), end = t0 + span * until;
            ISO_BANDS.forEach((hi, band) => {
                const lo = band ? ISO_BANDS[band - 1] : -1, s = Math.max(t0, lo), e = Math.min(end, hi);
                if (e > s) iso.pieces[band].push({ a, b, x0: (s - t0) / span, x1: (e - t0) / span, t0: s, t1: e });
            });
        };
        tracks.forEach(({ a, b, fwd, back }) => {
            const A = graph.nodes.get(a), B = graph.nodes.get(b);
            // 兩端都會長過來：在相遇處各畫各的；晚到的一方整段都比較晚就不畫
            let meet = fwd ? 1 : 0;
            if (fwd && back) {
                const sum = (fwd[1] - fwd[0]) + (back[1] - back[0]);
                meet = sum > 0 ? Math.min(Math.max((back[1] - fwd[0]) / sum, 0), 1) : fwd[0] <= back[0] ? 1 : 0;
            }
            if (fwd) cut(A, B, fwd, meet);
            if (back) cut(B, A, back, 1 - meet);
        });
    }

    // 某站在拉桿的時間內到得了的話要幾分鐘，否則 null
    function isoMinutes(id) {
        const r = iso.reached?.get(id);
        return r && r.arr - iso.time <= iso.limit ? r.arr - iso.time : null;
    }

    // 視角移到長出來的範圍。grow：只在長出畫面時才拉遠
    function fitIso(grow = false) {
        const box = { x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity };
        iso.reached.forEach((r, id) => {
            const n = graph.nodes.get(id);
            if (!n || n.x === null || isoMinutes(id) === null) return;
            box.x0 = Math.min(box.x0, n.x); box.x1 = Math.max(box.x1, n.x);
            box.y0 = Math.min(box.y0, n.y); box.y1 = Math.max(box.y1, n.y);
        });
        if (!(box.x1 >= box.x0)) return;
        resizeCanvas();
        const W = mapCanvas.clientWidth, H = mapCanvas.clientHeight, pad = 50;
        if (grow) {
            const [x0, y0] = toScreen({ x: box.x0, y: box.y0 }), [x1, y1] = toScreen({ x: box.x1, y: box.y1 });
            if (x0 >= 10 && y0 >= 10 && x1 <= W - 10 && y1 <= H - 10) return;
        }
        const closest = grow ? view.k : mode === 'geo' ? 111 * 60 : fitK * 5;      // 只有一兩站時不要放到最大
        const k = Math.min((W - pad * 2) / (box.x1 - box.x0), (H - pad * 2) / (box.y1 - box.y0), closest);
        view = { k, tx: W / 2 - k * (box.x0 + box.x1) / 2, ty: H / 2 - k * (box.y0 + box.y1) / 2 };
    }

    // 已經走到的路線。先畫晚的，早到的蓋在上面
    function drawIso(lineW) {
        if (!iso.reached) return;
        const c = mapCtx, now = iso.limit, colors = isoBandColors();
        c.lineWidth = lineW * 1.5 + 1.5;
        for (let band = ISO_BANDS.length - 1; band >= 0; band--) {
            c.beginPath();
            iso.pieces[band].forEach(p => {
                if (p.t0 >= now) return;
                const x1 = p.t1 <= now ? p.x1 : p.x0 + (p.x1 - p.x0) * (now - p.t0) / (p.t1 - p.t0);
                traceBetween(p.a, p.b, p.x0, x1);
            });
            c.strokeStyle = colors[band];
            c.stroke();
        }
    }

    // a → b 之間（含示意圖的轉角）從 x0 到 x1 的部分，0～1
    function traceBetween(a, b, x0, x1) {
        const pts = [a, ...(bendsBetween(a.id, b.id) || []), b].map(toScreen);
        const lens = pts.slice(1).map((p, i) => Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]));
        const total = lens.reduce((s, l) => s + l, 0), from = x0 * total, to = x1 * total;
        let done = 0, started = false;
        lens.forEach((len, i) => {
            const s = Math.max(from - done, 0), e = Math.min(to - done, len);
            done += len;
            if (!len || e <= s) return;
            const point = (d) => [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * d / len, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * d / len];
            if (!started) mapCtx.moveTo(...point(s));
            started = true;
            mapCtx.lineTo(...point(e));
        });
    }

    // 拉桿的位置、讀數與底色；底色就是圖例，還沒拉到的部分變淡
    function syncIsoSlider() {
        const slider = isoInput('limit'), step = isoToStep(iso.limit), colors = isoColors();
        if (isoFromStep(slider.value) !== iso.limit) slider.value = step;
        const at = slider.value / ISO_STEPS * 100;
        const text = iso.limit ? isoSpan(iso.limit) : '出發';
        slider.setAttribute('aria-valuetext', text);
        isoEl.querySelector('output').textContent = text;
        const fade = isDarkMode ? 'rgba(30, 30, 30, 0.72)' : 'rgba(255, 255, 255, 0.72)';
        isoEl.querySelector('.network-iso-track').style.background =
            `linear-gradient(to right, transparent ${at}%, ${fade} ${at}%), linear-gradient(to right, ${colors.join(', ')})`;
    }

    // 起站 → id 的走法：[{ label, from, to, dep, arr }]，label 為 null 的是步行
    function isoRoute(id) {
        const legs = [];
        for (let at = id; at && at !== iso.origin && legs.length < 60;) {
            const r = iso.reached.get(at);
            if (r.walk) {
                legs.unshift({ label: null, from: r.walk, to: at, arr: r.arr });
                at = r.walk;
            } else if (r.board) {
                legs.unshift({ label: r.label, from: r.board, to: at, dep: r.dep, arr: r.arr });
                at = r.src;
            } else break;        // 與起站同一站的別家公司
        }
        return legs;
    }

    function updateIsoSummary() {
        modal.classList.add('browse');
        syncIsoSlider();          // 深淺色切換後顏色也要跟著換
        isoEl.querySelector('b').textContent = `從 ${nodeName(iso.origin)} 出發`;
        if (iso.message) return summaryEl.append(sub(iso.message));
        if (!iso.focus) {
            const now = iso.limit, got = iso.spots.filter(s => s.min <= now), far = got[got.length - 1];
            const notes = [got.length > 1 ? `${isoSpan(now)}內到得了 ${got.length - 1} 個車站，最遠到 ${nodeName(far.id)}（${isoSpan(far.min)}）`
                : `${isoSpan(now)}內還到不了別的車站`];
            if (iso.time + now > 1440 && far.min < now * 0.9) notes.push('末班車後就沒有車了，想看完整範圍請把出發時間改早');
            if (iso.failed.length) notes.push(`未能載入：${iso.failed.join('、')}，範圍不完整，改一下條件會重新載入`);
            notes.forEach((text, i) => summaryEl.append(...(i ? [document.createElement('br')] : []), sub(text)));
            return;
        }

        const id = iso.focus, r = iso.reached.get(id);
        const head = document.createElement('div'), title = document.createElement('b');
        head.className = 'network-lines';
        const same = r && r.arr === iso.time;
        title.textContent = nodeName(id) + (same ? '（起站）' : r ? `　${isoSpan(r.arr - iso.time)}` : '');
        head.append(title);
        const action = (text, onClick) => {
            const btn = document.createElement('button');
            btn.className = 'pill-btn';
            btn.textContent = text;
            btn.addEventListener('click', onClick);
            head.append(btn);
        };
        if (!same) {
            action('改從這站出發', () => startIso(id));
            action('🔁 查轉乘', () => {
                const { origin, date, time } = iso, country = netCountry;
                const nation = !!net;
                close();
                if (nation) TransferUI.openNation(country, origin, id, null, [], { date, time });
                else TransferUI.open(origin, id, [], { date, time });
            });
        }
        summaryEl.append(head);
        if (!r) return summaryEl.append(sub(`${isoSpan(ISO_MAX)}內到不了`));
        isoRoute(id).forEach(leg => {
            const row = document.createElement('div');
            row.append(sub(leg.label === null ? `步行　${nodeName(leg.from)} → ${nodeName(leg.to)}　${formatTimeDisplay(leg.arr)} 到`
                : `${leg.label}　${nodeName(leg.from)} ${formatTimeDisplay(leg.dep)} → ${nodeName(leg.to)} ${formatTimeDisplay(leg.arr)}`));
            summaryEl.append(row);
        });
    }

    isoInput('limit').max = ISO_STEPS;
    isoEl.querySelector('.network-iso-ticks').replaceChildren(...ISO_TICKS.map(min => {
        const tick = document.createElement('span');
        tick.style.left = `${Math.sqrt(min / ISO_MAX) * 100}%`;
        tick.textContent = min < 60 ? `${min}分` : `${min / 60}小時`;
        return tick;
    }));
    isoInput('limit').addEventListener('input', (e) => {
        if (!iso) return;
        iso.limit = isoFromStep(e.target.value);
        updateSummary();
        if (iso.reached && iso.follow) fitIso(true);
        requestDraw();
    });
    isoEl.addEventListener('change', (e) => {
        if (!iso) return;
        if (e.target.name === 'limit') return ViewHistory.note();
        const date = isoInput('date').value, time = isoInput('time').value;
        if (!date || !time) return;             // 日期或時間還沒填完
        const [h, m] = time.split(':').map(Number);
        Object.assign(iso, { date, time: h * 60 + m });
        askIso();
    });
    isoEl.querySelector('button').addEventListener('click', () => {
        if (net) focus = iso.origin;
        else path = [iso.origin];
        stopIso();
        updateSummary();
        requestDraw();
        ViewHistory.note();
    });
    const isoState = () => iso && { origin: iso.origin, date: iso.date, time: iso.time, limit: iso.limit };

    // 進入該系統，並切到畫得到這條路線、這個車站的 view（沒有就停在預設 view）
    async function openLine(systemPath, segId, stationId) {
        close();
        await enterSystem(systemPath);
        if (currentSystemPath !== systemPath) return;
        const hit = Object.entries(settings.view_presets || {}).find(([, v]) =>
            getProcessedSegments(v.lines, topology).some(d => d.segId === segId && d.stations.some(st => st.id === stationId)));
        if (hit) handleRouteSwitch(hit[0]);
    }

    transferBtn.addEventListener('click', () => {
        if (!net || path.length < 2 || isClosed()) return;
        const ends = [path[0], path[path.length - 1]];
        close();
        TransferUI.openNation(netCountry, ...ends);
    });
    openBtn.addEventListener('click', () => (geo || !netCountry ? open() : openNetwork(netCountry)));
    applyBtn.addEventListener('click', apply);
    modeBtns.forEach(b => b.addEventListener('click', () => setMode(b.dataset.mode)));
    clearBtn.addEventListener('click', () => { path = []; options = []; updateSummary(); requestDraw(); });
    modal.querySelector('.info-modal-close').addEventListener('click', () => close());
    modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
    window.addEventListener('keydown', (e) => {
        if (!isOpen()) return;
        // capture 階段先攔下，避免同時觸發運行圖的快捷鍵（Esc 清空選取等）
        if (e.key === 'Escape') close();
        else if (e.key === 'Enter' && e.target.tagName !== 'BUTTON') apply();
        else return;
        e.preventDefault();
        e.stopImmediatePropagation();
    }, true);
    // 視窗縮放、手機轉向、下方說明文字換行都會改變畫布大小，畫布解析度與視角要跟著更新
    new ResizeObserver(() => {
        if (!isOpen() || !view) return;
        resizeCanvas();
        draw();
    }).observe(mapCanvas);

    // 側欄的路網圖按鈕要回到哪個全國路網圖（從全國轉乘查詢開啟的運行圖也適用）
    const setCountry = (country) => { netCountry = country; };

    // 上一頁／下一頁：開著的是哪個全國路網圖（null＝目前系統的）、再打開它
    const country = () => (modal.classList.contains('network') ? netCountry : null);
    const resume = (which, isoState = null) => {
        if (which) return openNetwork(which, null, isoState);
        open();
        if (isoState && isOpen()) startIso(isoState.origin, isoState);
    };

    // 車站面板的「等時圈」：直接打開路網圖並從這站畫圈。臨時組合、組合系統、沒有座標檔的系統改用全國路網圖
    function openIso(id) {
        const day = /^\d{4}-/.test(currentDate) ? { date: currentDate } : {};
        const nation = settings.network_country;
        if (!nation && geo && !settings.compose) {
            open();
            return startIso(id);
        }
        const which = nation || networkCountries.find(c => currentSystemPath.includes(`data/${c.id}/`));
        if (!which) return open();
        const dirs = settings.compose ? settings.compose.map(c => c.path) : [currentSystemPath];
        // 組合系統不知道這站是哪家的：每家都試，由 openNetwork 挑出存在的
        const ids = nation ? [id] : dirs.map(path => `${path.split('/').filter(Boolean).pop()}/${id}`);
        openNetwork(which, null, { origin: ids, ...day });
    }

    return { load, pick, openIso, isoState, openNetwork, getNetwork, today, stationIndex, composeAlong, setCountry, country, resume, isAvailable: () => !!geo };
})();

// ==========================================
// 🔁 轉乘查詢視窗：條件輸入、方案卡片、在運行圖上標出整段行程
//   查詢對象有兩種，共用同一個視窗：
//   - 目前開著的系統：直接用已載入的班表算（TransferSearch.search）
//   - 全國（nation ≠ null）：車站與路線取自全國路網圖，班表由 transfer_worker.js 在背景載入並計算
// ==========================================
const TransferUI = (() => {
    const $ = (id) => document.getElementById(id);
    const modal = $('transfer-modal'), resultsEl = $('transfer-results');
    const fromInput = $('transfer-from'), toInput = $('transfer-to');
    const timeInput = $('transfer-time'), dateInput = $('transfer-date'), dayBtns = $('transfer-day');
    const mctSelect = $('transfer-mct'), maxSelect = $('transfer-max'), typesEl = $('transfer-types');
    const mapBtn = $('transfer-map'), backBtn = $('transfer-back');
    const viewBar = $('transfer-view-bar'), othersBtn = $('transfer-others');
    const modeBtns = modal.querySelectorAll('.transfer-mode button');
    const sortBtns = modal.querySelectorAll('.transfer-sort button');
    const PAGE = 6;
    const NEAR = 240;                      // 「轉乘少／時間短」先排離所選時間這麼多分鐘內的方案

    let sysTopology = null, sysTimetable = null;
    let from = null, to = null;            // 車站 id
    let vias = [];                         // 經由站，依序：[{ id, stay, input }]，stay＝至少停留幾分鐘（0＝只經過）
    const viasEl = $('transfer-vias'), addViaBtn = $('transfer-add-via');
    const MAX_VIAS = 8;
    const STAYS = [[0, '只經過'], [15, '停 15 分'], [30, '停 30 分'], [60, '停 1 小時'], [90, '停 1.5 小時'], [120, '停 2 小時'],
        [180, '停 3 小時'], [240, '停 4 小時'], [360, '停 6 小時'], [480, '停 8 小時'], [720, '停 12 小時']];
    let mode = 'dep';                      // 'dep' 出發時間之後 | 'arr' 抵達時間之前
    let excluded = new Set();
    let sortBy = 'time';                   // 'time' 最早抵達（查抵達時為最晚出發）| 'transfers' | 'duration'
    let journeys = [], ranked = [], count = PAGE, opened = null;
    let shown = null;                      // 正顯示在運行圖上的方案 { journey, nos, filter, timetable, pieces }
    let showOthers = false;                // 運行圖上是否連其他列車一起顯示（換看別的方案時沿用）
    let nation = null;                     // 全國查詢：{ country, net, stations, choices, date, home }
    const scopeEl = $('transfer-scope'), scopeBtns = scopeEl.querySelectorAll('button');

    const isOpen = () => modal.style.display !== 'none';
    const el = (tag, cls, ...children) => {
        const e = document.createElement(tag);
        if (cls) e.className = cls;
        e.append(...children);
        return e;
    };
    const stations = () => (nation ? nation.stations : TransferSearch.getIndex().stations);
    const nameOf = (sid) => stations().get(sid)?.name || sid;
    const duration = (min) => min >= 60 ? `${Math.floor(min / 60)}時${String(min % 60).padStart(2, '0')}分` : `${min}分`;
    const dayOf = (min) => Math.floor(min / 1440);
    // 全國查詢可能跨好幾天：不是查詢當天的時刻印出日期
    const dateOf = (day) => {
        const d = new Date(nation.date + 'T00:00:00Z');
        d.setUTCDate(d.getUTCDate() + day);
        return d.toISOString().slice(0, 10);
    };
    const monthDay = (day) => dateOf(day).slice(5).split('-').map(Number).join('/');
    const clock = (min) => (!dayOf(min) ? '' : nation ? `${monthDay(dayOf(min))} ` : '隔日 ') + formatTimeDisplay(min);
    const parseTime = () => {
        const [h, m] = (timeInput.value || '00:00').split(':').map(Number);
        return h * 60 + m;
    };
    function trainLabel(train) {
        if (nation) return train.label;            // 全國查詢：由 transfer_worker.js 備好（班表自己的 label 是另一回事：下一家公司的種別）
        const parts = [];
        if (settings.show_train_type !== false && train.type) parts.push(train.type);
        if (settings.show_train_id !== false) parts.push(TransferSearch.noOf(train).split('|')[0]);
        return parts.join(' ') || '列車';
    }
    const trainColor = (train) => getColor(nation ? train.color : getTrainColorValue(train.type));
    // 底色上的文字用黑或白，看哪個清楚
    function inkOn(hex) {
        const h = hex.replace('#', '');
        const full = h.length === 3 ? [...h].map(c => c + c).join('') : h;
        const [r, g, b] = [0, 2, 4].map(i => parseInt(full.slice(i, i + 2), 16));
        return r * 0.299 + g * 0.587 + b * 0.114 > 140 ? '#111111' : '#FFFFFF';
    }

    // ---------- 車站輸入 ----------
    // 名稱相符的車站，完全相同 > 開頭相同 > 包含，再依停靠班次數
    function matchStations(text) {
        const key = normalizeText(text.trim());
        if (!key) return [];
        const weight = (nation ? nation.net.weights : window.globalStationWeights) || {};
        const found = [];
        (nation ? nation.choices : stations()).forEach(s => {
            const n = s.key ?? (s.key = normalizeText(s.name));
            const score = n === key ? 3 : n.startsWith(key) ? 2 : n.includes(key) ? 1 : 0;
            if (score) found.push({ s, score, w: weight[s.id] || 0 });
        });
        return found.sort((a, b) => b.score - a.score || b.w - a.w).map(f => f.s);
    }

    function setStation(which, id) {
        if (which === 'from') from = id; else to = id;
        (which === 'from' ? fromInput : toInput).value = id ? nameOf(id) : '';
    }

    // 經由站的輸入列；stops：[{ id, stay }]
    function setVias(stops) {
        vias = stops.map(({ id, stay }) => ({ id, stay }));
        viasEl.replaceChildren(...vias.map((via, i) => {
            const input = el('input', ''), list = el('div', 'search-dropdown'), stay = el('select', ''), remove = el('button', 'pill-btn', '✕');
            const label = `經由 ${i + 1}`;
            input.type = 'text';
            input.placeholder = '經由站';
            input.autocomplete = 'off';
            input.value = via.id ? nameOf(via.id) : '';
            input.setAttribute('aria-label', label);
            list.style.display = 'none';
            stay.append(...STAYS.map(([min, text]) => new Option(text, min, false, min === via.stay)));
            stay.setAttribute('aria-label', `${label} 停留時間`);
            stay.addEventListener('change', () => { via.stay = Number(stay.value); if (via.id) run(); });
            remove.title = '移除這個經由站';
            remove.addEventListener('click', () => { setVias(vias.filter(v => v !== via)); if (via.id) run(); });
            via.input = input;
            bindStationInput(input, list, () => via.id, (id) => { via.id = id; });
            return el('div', 'transfer-via', el('span', 'transfer-via-label', label), el('div', 'transfer-station', input, list), stay, remove);
        }));
        addViaBtn.disabled = vias.length >= MAX_VIAS;
    }

    // get／set：讀寫這個輸入框對應的車站 id
    function bindStationInput(input, listEl, get, set) {
        let items = [], focus = -1;
        const hide = () => { listEl.style.display = 'none'; };
        const choose = (s) => { set(s.id); input.value = nameOf(s.id); };
        const pick = (s) => { choose(s); hide(); run(); };
        const render = () => {
            items = matchStations(input.value).slice(0, 30);
            focus = items.length ? 0 : -1;
            listEl.replaceChildren(...items.map((s, i) => {
                const row = el('div', 'search-item' + (i === focus ? ' search-item-active' : ''),
                    el('span', '', s.name), el('span', 'transfer-line-name', s.about || s.lines.slice(0, 2).join('、')));
                // mousedown：要搶在輸入框 blur 之前
                row.addEventListener('mousedown', (e) => { e.preventDefault(); pick(s); });
                return row;
            }));
            listEl.style.display = items.length ? 'block' : 'none';
        };
        input.addEventListener('input', () => {
            set(null);
            render();
        });
        input.addEventListener('focus', () => input.select());
        input.addEventListener('blur', () => {
            hide();
            // 沒從清單選：名稱對得上就採用最符合的站
            if (!get() && input.value.trim()) {
                const best = matchStations(input.value)[0];
                if (best) { choose(best); run(); }
            }
        });
        input.addEventListener('keydown', (e) => {
            if (e.isComposing) return;
            if (e.key === 'Enter' && listEl.style.display !== 'none' && items[focus]) {
                pick(items[focus]);
                if (input === fromInput && !to) toInput.focus(); else input.blur();
            } else if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && items.length) {
                e.preventDefault();
                focus = (focus + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
                [...listEl.children].forEach((r, i) => r.classList.toggle('search-item-active', i === focus));
                listEl.children[focus].scrollIntoView({ block: 'nearest' });
            }
        });
    }

    // ---------- 日期 ----------
    async function changeDate(value) {
        if (nation) { nation.date = value; return run(); }
        if (value === currentDate) return;
        resultsEl.replaceChildren(el('div', 'transfer-message', '載入時刻表中…'));
        await loadTimetableData(value);
        const main = $('datePicker')._flatpickr;
        if (main && settings.calendar_type === 'WEEKDAY_BITMAP') main.setDate(currentDate, false);
        syncDate();
        syncTypes();
        run();
    }

    function syncDate() {
        const calendar = !!nation || settings.calendar_type === 'WEEKDAY_BITMAP';
        const select = !nation && settings.calendar_type === 'WEEKEND_SELECT';
        dateInput.style.display = calendar ? '' : 'none';
        dayBtns.style.display = select ? '' : 'none';
        if (dateInput._flatpickr) dateInput._flatpickr.destroy();
        if (calendar) {
            const config = { defaultDate: nation ? nation.date : currentDate, dateFormat: 'Y-m-d', disableMobile: true,
                             onChange: (d, str) => changeDate(str) };
            const dates = nation ? nation.net.dates : datesLimited() ? availableDates : null;
            if (dates) config.enable = dates;
            flatpickr(dateInput, config);
        }
        if (select) dayBtns.querySelectorAll('button').forEach(b => b.classList.toggle('active', b.dataset.day === currentDate));
    }
    const datesLimited = () => ['DAILY_FILE', 'SINGLE_FILE'].includes(settings.data_fetch_strategy) && availableDates.length > 0;

    // ---------- 車種 ----------
    function syncTypes() {
        // 全國的車種有好幾百個，改列幾個大類（network.json 的 transfer_filters）
        const types = new Set(nation ? nation.net.transfer_filters.map(f => f.name) : timetable.map(t => t.type).filter(Boolean));
        const order = nation ? [...types] : settings._rawOrder || [];
        const rank = (t) => order.includes(t) ? order.indexOf(t) : order.length;
        const show = types.size > 1 && (!!nation || settings.show_train_type !== false);
        $('transfer-types-row').style.display = show ? '' : 'none';
        excluded = new Set(show ? [...excluded].filter(t => types.has(t)) : []);
        typesEl.replaceChildren(...[...types].sort((a, b) => rank(a) - rank(b)).map(type => {
            const b = el('button', 'transfer-type', type);
            b.classList.toggle('off', excluded.has(type));
            b.setAttribute('aria-pressed', String(!excluded.has(type)));
            b.addEventListener('click', () => {
                if (!excluded.delete(type)) excluded.add(type);
                b.classList.toggle('off', excluded.has(type));
                b.setAttribute('aria-pressed', String(!excluded.has(type)));
                run();
            });
            return b;
        }));
    }

    // ---------- 查詢與結果 ----------
    function run() {
        opened = null;
        journeys = [];
        const message = (text) => resultsEl.replaceChildren(el('div', 'transfer-message', text));
        if (!from || !to) return message('選擇起站與迄站後，就會列出直達與轉乘方案');
        const typo = vias.find(v => !v.id && v.input.value.trim());
        if (typo) return message(`找不到經由站「${typo.input.value.trim()}」`);
        const chosen = vias.filter(v => v.id);         // 還沒填的經由站先不算
        const stops = [from, ...chosen.map(v => v.id), to], stays = chosen.map(v => v.stay);
        const s = stations();
        const twice = stops.findIndex((id, i) => i && s.get(id).group === s.get(stops[i - 1]).group);
        if (twice > 0) return message(chosen.length ? `「${nameOf(stops[twice])}」連續出現兩次` : '起站與迄站相同');
        if (nation) return askWorker(message, stops, stays);
        const search = (list, limit) => TransferSearch.search(list, stays, { minTransfer: Number(mctSelect.value), excluded, maxTransfers: limit });
        const { MAX_TRANSFERS, MAX_CHAIN } = TransferSearch;
        // 有經由站時各段都要算一遍，先用少一點的轉乘次數試
        const limits = maxSelect.value !== '' ? [Number(maxSelect.value)] : chosen.length ? [10, MAX_CHAIN] : [MAX_TRANSFERS];
        for (const limit of limits) if (!journeys.length) journeys = search(stops, limit);
        const failed = journeys.length || !chosen.length ? -1
            : stops.findIndex((id, i) => i + 1 < stops.length && !search([id, stops[i + 1]], limits[limits.length - 1]).length);
        showResults(message, stops, failed);
    }

    // failed：找不到班次的是第幾段（有經由站時），-1＝不是單獨某一段的問題
    function showResults(message, stops, failed = -1) {
        const max = maxSelect.value;
        const span = nation ? '這幾天' : '這一天';
        const hint = excluded.size ? `。目前排除了 ${[...excluded].join('、')}，可到「更多條件」加回來`
            : nation && stops.length === 2 && max === '' ? '。可以加幾個經由站，分段查詢' : '';
        if (!journeys.length) return message((failed >= 0 ? `第 ${failed + 1} 段「${nameOf(stops[failed])} → ${nameOf(stops[failed + 1])}」` : '') +
            (max === '' ? `${span}沒有到得了的方案` : Number(max) ? `${span}找不到轉乘 ${max} 次以內的方案` : `${span}沒有直達車`) + hint);

        rank();
        resultsEl.scrollTop = 0;
    }

    // ---------- 全國查詢（背景執行） ----------
    let worker = null, asked = 0, waiting = null, idleTimer = 0;
    const IDLE = 5 * 60 * 1000;            // 視窗關著超過這麼久就結束背景程式，釋放班表佔用的記憶體

    function startWorker() {
        if (!worker) {
            // 版本號沿用 index.html 引用 core.js 的那個，改版時才不會讀到舊檔
            const version = new URL(document.querySelector('script[src^="core.js"]').src).search;
            worker = new Worker('transfer_worker.js' + version);
            worker.onmessage = ({ data }) => { if (waiting && data.id === waiting.id) waiting.done(data); };
            worker.onerror = (e) => {
                console.error('全國轉乘查詢無法執行', e.message);
                worker = null;
                if (waiting) waiting.done({ error: e.message });
            };
        }
        return worker;
    }

    // 等時圈（NetworkMap）：done 會先收到幾次 { progress }，最後是 { stations } 或 { error }。net.system 有值＝只算那個系統
    function reach(net, from, { date, time, limit }, done) {
        startWorker();
        const id = ++asked;
        waiting = { id, done: (data) => {
            if (!data.progress) { waiting = null; idleTimer = Date.now(); }
            done(data);
        } };
        worker.postMessage({ reach: true, id, date, time, limit, from, systems: net.system ? [net.system] : systemsWithin(net, from, limit), config: workerConfig(net) });
    }
    const workerConfig = (net) => ({ scope: net.system || net.scope, transfers: net.transfers, through: net.through, transfer_walk: net.transfer_walk, holiday_calendar: net.holiday_calendar, filters: net.transfer_filters });

    function askWorker(message, stops, stays) {
        startWorker();
        const { net, date } = nation;
        const id = ++asked;
        message('搜尋中…');
        waiting = { id, done: (data) => {
            if (data.progress) return message(data.progress);
            waiting = null;
            if (data.error) return message('時刻表載入失敗，請檢查網路後再試一次');
            journeys = data.journeys;
            showResults(message, stops, data.failed);
        } };
        worker.postMessage({
            id, date, stops, stays, mode, time: parseTime(), names: stops.map(nameOf),
            paths: stops.slice(1).map((to, i) => systemsBetween(net, stops[i], to)),
            config: workerConfig(net),
            options: { minTransfer: Number(mctSelect.value), excluded: [...excluded],
                       maxTransfers: maxSelect.value === '' ? null : Number(maxSelect.value) },
        });
    }

    // 全國路網的里程圖。新幹線快所以打折
    function roadsOf(net) {
        if (!net.roads) {
            const index = new Map(), roads = [], sections = [];
            const at = (id) => { if (!index.has(id)) { index.set(id, roads.length); roads.push([]); } return index.get(id); };
            const join = (x, y, cost) => { roads[x].push([y, cost]); roads[y].push([x, cost]); };
            net.topology.segments.forEach(seg => seg.stations.forEach((st, i) => {
                if (!i) return at(st.id);
                const x = at(seg.stations[i - 1].id), y = at(st.id);
                const cost = Math.max(Math.abs(st.km - seg.stations[i - 1].km), 0.1) * (seg.map_style === 'rail' ? 0.35 : 1);
                join(x, y, cost);
                sections.push([x, y, cost, seg.member.path]);
            }));
            net.transfers.forEach(([p, q]) => { if (index.has(p) && index.has(q)) join(index.get(p), index.get(q), 3); });
            net.roads = { index, roads, sections };
        }
        return net.roads;
    }

    // 從 id 到每一站的最短里程（roadsOf 的編號）
    function costsFrom(net, id) {
        const { index, roads } = roadsOf(net);
        const cost = new Float64Array(roads.length).fill(Infinity);
        const first = index.get(id);
        cost[first] = 0;
        // 依成本分桶（1 km 一桶）：比堆積簡單，桶內重複放入的由成本比對略過
        const buckets = [[first]];
        for (let n = 0; n < buckets.length; n++) for (const u of buckets[n] || []) {
            if (Math.floor(cost[u]) < n) continue;
            for (const [v, c] of roads[u]) if (cost[u] + c < cost[v]) {
                cost[v] = cost[u] + c;
                const m = Math.floor(cost[v]);
                (buckets[m] = buckets[m] || []).push(v);
            }
        }
        return cost;
    }

    // minutes 分鐘內可能到得了的公司（等時圈）：平均每分鐘 2 km（在來線時速 120、新幹線約 340）也到不了的就不必載入
    function systemsWithin(net, id, minutes) {
        const cost = costsFrom(net, id), paths = new Set();
        roadsOf(net).sections.forEach(([u, v, , path]) => { if (Math.min(cost[u], cost[v]) <= minutes * 2) paths.add(path); });
        return [...paths];
    }

    // 這兩站之間可能用得到的公司：經過該公司某一段的最短走法，不超過整體最短走法的 1.5 倍 + 60。
    // 門檻是拿「全日本都載入」的結果比對出來的，約百組站對都沒有漏掉公司
    function systemsBetween(net, a, b) {
        const { index, sections } = roadsOf(net);
        const x = costsFrom(net, a), y = costsFrom(net, b);
        const limit = x[index.get(b)] * 1.5 + 60;
        const paths = new Set();
        sections.forEach(([u, v, cost, path]) => {
            if (Math.min(x[u] + y[v], x[v] + y[u]) + cost <= limit) paths.add(path);
        });
        return [...paths];
    }

    // via：從單一系統切過來時一起帶過來的經由站；when：{ date, time }，從等時圈過來時沿用那邊的出發時刻
    async function openNation(country, fromId = null, toId = null, home = null, via = [], when = null) {
        modal.style.display = 'flex';
        if (!nation || nation.country !== country) {
            resultsEl.replaceChildren(el('div', 'transfer-message', '車站資料載入中…'));
            let net;
            try {
                net = await NetworkMap.getNetwork(country);
            } catch (e) {
                console.error('全國路網圖載入失敗', e);
                resultsEl.replaceChildren(el('div', 'transfer-message', '車站資料載入失敗，請檢查網路後再開一次'));
                return;
            }
            const all = NetworkMap.stationIndex(net);
            // 同名又可互相轉乘的站（各公司的東京站）在清單裡只列一個
            const choices = new Map();
            all.forEach(s => {
                const key = `${s.group[0]}|${s.name}`;
                const old = choices.get(key);
                if (!old) return choices.set(key, { id: s.id, name: s.name, members: [s.member.name], lines: s.lines, group: s.group });
                if (!old.members.includes(s.member.name)) old.members.push(s.member.name);
                if ((net.weights[s.id] || 0) > (net.weights[old.id] || 0)) old.id = s.id;
            });
            choices.forEach(c => {
                c.about = c.members.length > 1 ? c.members.slice(0, 3).join('・') : `${c.members[0]}　${c.lines[0]}`;
            });
            const offset = net.timezone_offset;
            nation = { country, net, stations: all, choices: [...choices.values()],
                       date: NetworkMap.today(net) };
            from = to = null;
            fromInput.value = toInput.value = '';
            setVias([]);
            excluded = new Set();
            timeInput.value = formatTimeDisplay(getCurrentSystemMinutes(offset));
            sysTopology = sysTimetable = null;     // 回到單一系統時條件重來
            syncDate();
            syncTypes();
            run();
        }
        nation.home = home;
        syncScope();
        if (when) {
            nation.date = when.date;
            timeInput.value = formatTimeDisplay(when.time);
            mode = 'dep';
            modeBtns.forEach(b => b.classList.toggle('active', b.dataset.mode === mode));
            syncDate();
        }
        if (fromId && toId && nation.stations.has(fromId) && nation.stations.has(toId) && (fromId !== from || toId !== to || via.length || when)) {
            setStation('from', fromId);
            setStation('to', toId);
            setVias(via);
            run();
        }
        if (!from && matchMedia('(hover: hover)').matches) fromInput.focus();
    }

    const countryOf = (path) => networkCountries.find(c => path.includes(`data/${c.id}/`));

    // 標題與「這個系統｜全日本」切換；只有收錄在全國路網圖裡的系統才切得過去
    function syncScope() {
        const country = nation ? nation.country : countryOf(currentSystemPath);
        $('transfer-title').textContent = nation && !nation.home ? `${country.network.scope}轉乘查詢` : '轉乘查詢';
        scopeEl.style.display = nation ? (nation.home ? '' : 'none') : country && !settings.compose ? '' : 'none';
        if (country) scopeBtns[1].textContent = country.network.scope;
        scopeBtns.forEach(b => b.classList.toggle('active', (b.dataset.scope === 'nation') === !!nation));
        mapBtn.style.display = nation || NetworkMap.isAvailable() ? '' : 'none';
    }

    function switchScope(scope) {
        if ((scope === 'nation') === !!nation) return;
        const key = currentSystemPath.split('/').filter(Boolean).pop();
        const ends = [from, to];
        if (scope === 'nation') {
            const country = countryOf(currentSystemPath);
            openNation(country, ...(ends[0] && ends[1] ? ends.map(id => `${key}/${id}`) : [null, null]), currentSystemPath,
                vias.filter(v => v.id).map(v => ({ ...v, id: `${key}/${v.id}` })));
        } else {
            // 起訖都在這個系統裡就帶回來
            const local = (id) => (id ? nation.stations.get(id).group : []).find(x => x.startsWith(`${key}/`))?.slice(key.length + 1);
            const own = ends.map(local), via = vias.map(v => ({ ...v, id: local(v.id) })).filter(v => v.id);
            nation = null;
            if (own[0] && own[1]) open(...own, via); else open();
        }
    }

    // 符合時間條件的方案依偏好排序
    function rank() {
        const t = parseTime(), dep = mode === 'dep';
        const byTime = (a, b) => dep ? a.arr - b.arr || b.dep - a.dep : b.dep - a.dep || a.arr - b.arr;
        const main = {
            time: () => 0,
            transfers: (a, b) => a.transfers - b.transfers,
            duration: (a, b) => (a.arr - a.dep) - (b.arr - b.dep),
        }[sortBy];
        const far = (j) => sortBy !== 'time' && (dep ? j.dep - t : t - j.arr) > NEAR ? 1 : 0;
        ranked = journeys.filter(j => dep ? j.dep >= t : j.arr <= t)
            .sort((a, b) => far(a) - far(b) || main(a, b) || byTime(a, b) || a.transfers - b.transfers);
        count = PAGE;
        render();
    }

    function render() {
        const dep = mode === 'dep', t = parseTime();
        const list = ranked.slice(0, count);
        const out = [];
        const more = (text, action) => {
            const b = el('button', 'transfer-more', text);
            b.addEventListener('click', action);
            return b;
        };
        // 時間條件之外還有班次：往前（查出發）或往後（查抵達）挪一小時再查
        if (ranked.length < journeys.length) out.push(more(dep ? '◀ 提早 1 小時出發' : '延後 1 小時抵達 ▶', () => {
            timeInput.value = formatTimeDisplay(Math.min(Math.max(t + (dep ? -60 : 60), 0), 1439));
            run();
        }));
        if (!list.length) {
            out.push(el('div', 'transfer-message', dep
                ? `${timeInput.value} 之後已沒有到得了的班次` : `沒有 ${timeInput.value} 前到得了的班次`));
        } else {
            const fastest = Math.min(...list.map(j => j.arr - j.dep));
            const fewest = Math.min(...list.map(j => j.transfers));
            const mixed = list.some(j => j.transfers !== fewest);
            const slowest = Math.max(...list.map(j => j.arr - j.dep));
            list.forEach(j => out.push(card(j, {
                fastest: list.length > 1 && j.arr - j.dep === fastest,
                fewest: mixed && fewest > 0 && j.transfers === fewest,
                width: (j.arr - j.dep) / slowest,
            })));
        }
        if (count < ranked.length) out.push(more('▼ 更多方案', () => { count += PAGE; render(); }));
        resultsEl.replaceChildren(...out);
        // 太窄放不下車次的色條不印字（點開有完整資訊）
        const cramped = [...resultsEl.querySelectorAll('.transfer-leg')].filter(p => p.scrollWidth > p.clientWidth);
        cramped.forEach(p => { p.textContent = ''; });
    }

    function card(j, { fastest, fewest, width }) {
        const total = j.arr - j.dep, stops = j.legs.filter(l => l.via && l.via.stay).length;
        const head = el('div', 'transfer-card-head',
            el('b', '', `${clock(j.dep)} → ${clock(j.arr)}`),
            el('span', '', duration(total)),
            el('span', '', [j.transfers && `轉乘 ${j.transfers} 次`, stops && `停留 ${stops} 站`].filter(Boolean).join('・') || '直達'));
        if (fastest) head.append(el('span', 'transfer-badge', '最快'));
        if (fewest) head.append(el('span', 'transfer-badge alt', '轉乘最少'));

        // 色條：長度按時間比例，等車留空
        const bar = el('div', 'transfer-bar');
        bar.style.width = `${Math.max(width * 100, 25)}%`;
        const changes = [], visited = [];
        const walkGap = (walk) => {
            if (!walk) return;
            const gap = el('div', 'transfer-gap');
            gap.style.flexGrow = walk.min;
            bar.append(gap);
        };
        walkGap(j.walkFrom);
        j.legs.forEach((leg, i) => {
            const prev = j.legs[i - 1];
            if (prev && leg.dep > prev.arr) {
                const gap = el('div', leg.through ? 'transfer-gap through' : 'transfer-gap');
                gap.style.flexGrow = leg.dep - prev.arr;
                bar.append(gap);
            }
            if (leg.via) visited.push(`${nameOf(leg.via.sid)}（${leg.through ? '同一班車' : `${leg.via.stay ? '停留' : '轉乘'} ${duration(leg.dep - prev.arr)}`}）`);
            else if (prev && !leg.through) changes.push(`${nameOf(prev.to)}（${duration(leg.dep - prev.arr)}）`);
            const color = trainColor(leg.train);
            const part = el('div', 'transfer-leg', trainLabel(leg.train));
            part.style.cssText = `flex-grow:${Math.max(leg.arr - leg.dep, 1)};background:${color};color:${inkOn(color)}`;
            part.title = `${trainLabel(leg.train)}　${formatTimeDisplay(leg.dep)} ${nameOf(leg.from)} → ${formatTimeDisplay(leg.arr)} ${nameOf(leg.to)}`;
            bar.append(part);
        });
        walkGap(j.walkTo);

        const toggle = el('button', 'transfer-card-toggle', head, bar);
        if (visited.length) toggle.append(el('div', 'transfer-changes via', `經由：${visited.join('、')}`));
        if (changes.length) toggle.append(el('div', 'transfer-changes', `轉乘：${changes.join('、')}`));
        const box = el('div', 'transfer-card', toggle);
        const setOpen = (on) => {
            box.classList.toggle('open', on);
            toggle.setAttribute('aria-expanded', String(on));
            const old = box.querySelector('.transfer-detail');
            if (old) old.remove();
            if (on) box.append(detail(j));
        };
        toggle.addEventListener('click', () => {
            const on = opened !== j;
            resultsEl.querySelectorAll('.transfer-card.open').forEach(c => c._setOpen(false));
            opened = on ? j : null;
            if (on) setOpen(true);
        });
        box._setOpen = setOpen;
        setOpen(opened === j);
        return box;
    }

    // 不必下車的換車次：拆解的列車要一開始就坐對車廂
    function throughNote(prev, leg) {
        const no = TransferSearch.noOf(leg.train);
        const c = (prev.train.coupled_with || []).find(x => String(x.train_id) === no);
        if (c && c.action === 'split') return `在 ${nameOf(leg.from)} 拆解：請一開始就搭乘 ${trainLabel(leg.train)} 的車廂，不用下車`;
        if (c && c.action === 'merge') return `在 ${nameOf(leg.from)} 與 ${trainLabel(leg.train)} 併結，不用下車`;
        return '同一列車直通，不用下車';
    }

    // 到了經由站之後：坐同一班車繼續、轉乘，或停留一陣子
    function viaNote(prev, leg) {
        const name = nameOf(leg.via.sid), wait = duration(leg.dep - prev.arr);
        if (leg.through) return `經由 ${name}：${throughNote(prev, leg)}`;
        const reach = nameOf(prev.to) !== name ? `步行到 ${name} 站，` : '', leave = nameOf(leg.from) !== name ? `，再步行到 ${nameOf(leg.from)} 站` : '';
        return `經由 ${name}：${reach}${leg.via.stay ? '停留' : '轉乘，等'} ${wait}${leave}`;
    }

    function detail(j) {
        const box = el('div', 'transfer-detail');
        // 行程跨到別天時，在日期改變的地方插一行日期
        let day = 0;
        const stop = (min, sid) => {
            const row = el('div', 'transfer-stop', el('span', 'transfer-time', formatTimeDisplay(min)), nameOf(sid));
            if (nation && dayOf(min) !== day) {
                day = dayOf(min);
                row.prepend(el('div', 'transfer-day-label', monthDay(day)));
            }
            return row;
        };
        // 起訖站與實際上下車的站不同、要走過去的（東京↔大手町）
        const walkTo = (sid, walk) => el('div', 'transfer-wait', `步行到 ${nameOf(sid)} 站（約 ${duration(walk.min)}）`);
        if (j.walkFrom) box.append(stop(j.dep, j.walkFrom.sid), walkTo(j.legs[0].from, j.walkFrom));
        j.legs.forEach((leg, i) => {
            const prev = j.legs[i - 1];
            if (prev) {
                const wait = leg.dep - prev.arr;
                box.append(el('div', leg.via ? 'transfer-wait via' : 'transfer-wait', leg.via ? viaNote(prev, leg) : leg.through ? throughNote(prev, leg)
                    : nameOf(prev.to) !== nameOf(leg.from) ? `步行到 ${nameOf(leg.from)} 站轉乘（共 ${duration(wait)}）` : `轉乘，等 ${duration(wait)}`));
            }
            const dest = nameOf(leg.train.dest || (() => {
                const last = leg.train.segments.filter(s => s.s.length).slice(-1)[0];
                return String(last.s[last.s.length - 1]);
            })());
            const ride = el('div', 'transfer-ride', el('b', '', trainLabel(leg.train)),
                ` 往 ${dest}　${duration(leg.arr - leg.dep)}・${leg.count || leg.stops.length - 1} 站`);
            ride.style.borderLeftColor = trainColor(leg.train);
            box.append(stop(leg.dep, leg.from), ride, stop(leg.arr, leg.to));
        });
        if (j.walkTo) box.append(walkTo(j.walkTo.sid, j.walkTo), stop(j.arr, j.walkTo.sid));
        const addShow = (text, action) => {
            const show = el('button', 'pill-btn transfer-show', text);
            show.addEventListener('click', action);
            box.append(show);
        };
        if (!nation) addShow('在運行圖顯示', () => showOnDiagram(j));
        else {
            // 運行圖一次只畫一天，跨日的行程一天一張
            const parts = splitByDay(j);
            parts.forEach(p => addShow(parts.length > 1 ? `在運行圖顯示 ${monthDay(p.day)} 的部分` : '在運行圖顯示', () => showNationPart(p)));
        }
        return box;
    }

    // ---------- 在運行圖顯示 ----------
    // 一段搭乘在各實體路段上經過的點（含通過站）：[{ segId, pts: [[sid, 時刻], ...] }]
    function legPieces(leg) {
        if (leg.pieces) return leg.pieces;
        const a = leg.stops[0].out, b = leg.stops[leg.stops.length - 1].in;
        const pieces = [];
        for (let k = a[0]; k <= b[0]; k++) {
            const seg = leg.train.segments[k];
            if (seg.is_other || !seg.s.length) continue;
            const i0 = k === a[0] ? a[1] : 0, i1 = k === b[0] ? b[1] : seg.s.length - 1;
            const pts = [];
            for (let i = i0; i <= i1; i++) {
                if (i > i0) pts.push([seg.s[i], seg.t[i * 2]]);
                if (i < i1) pts.push([seg.s[i], seg.t[i * 2 + 1]]);
            }
            if (i1 > i0) pieces.push({ segId: seg.id, pts });
        }
        return pieces;
    }

    // 整段行程 → view preset 的切片 [{ id, from, to }]
    function journeySlices(j, segments = topology.segments) {
        const slices = [];
        j.legs.flatMap(legPieces).forEach(({ segId, pts }) => {
            const line = segments.find(s => s.id === segId)?.stations;
            if (!line) return;
            const ids = pts.map(p => p[0]).filter((id, i, all) => id !== all[i - 1]);
            const at = (id) => line.flatMap((st, i) => st.id === id ? [i] : []);
            let cur = null;
            const fresh = [];
            for (let n = 1; n < ids.length; n++) {
                // 環狀路段同一站可能有兩個索引：優先接續上一步，其次取最近的一對
                const pairs = at(ids[n - 1]).flatMap(x => at(ids[n]).map(y => [x, y]));
                if (!pairs.length) continue;
                const cost = ([x, y]) => Math.abs(x - y) * 2 + (cur && cur.to !== x ? 1 : 0);
                const [x, y] = pairs.reduce((p, q) => cost(q) < cost(p) ? q : p);
                if (cur && cur.to === x && (cur.to > cur.from) === (y > x)) cur.to = y;
                else fresh.push(cur = { id: segId, from: x, to: y });
            }
            // 折返或重複經過同一段鐵軌時併入已有的切片，同一站不重複畫
            fresh.forEach(s => {
                const [l, h] = [Math.min(s.from, s.to), Math.max(s.from, s.to)];
                const same = slices.find(o => o.id === s.id &&
                    Math.min(h, Math.max(o.from, o.to)) > Math.max(l, Math.min(o.from, o.to)));
                const prev = slices[slices.length - 1];
                if (same) {
                    const down = same.to > same.from;
                    const nl = Math.min(l, same.from, same.to), nh = Math.max(h, same.from, same.to);
                    [same.from, same.to] = down ? [nl, nh] : [nh, nl];
                } else if (prev && prev.id === s.id && prev.to === s.from && (prev.to > prev.from) === (s.to > s.from)) {
                    prev.to = s.to;
                } else slices.push(s);
            });
        });
        return slices;
    }

    function showOnDiagram(j) {
        const lines = journeySlices(j);
        if (!lines.length) return;
        const first = nameOf(j.legs[0].from), last = nameOf(j.legs[j.legs.length - 1].to);
        const nos = new Set(j.legs.map(l => TransferSearch.noOf(l.train)));
        present({ journey: j, nos, types: j.legs.map(l => l.train.type), pieces: j.legs.map(legPieces) }, lines, first, last);
    }

    // 跨日行程依運行圖的日期分段，時刻改成以該日 0:00 起算
    const AXIS_END = TOTAL_MINUTES;
    function splitByDay(j) {
        const parts = [];
        j.legs.forEach(leg => {
            // 深夜車留在始發那天的圖（時間軸到 26:00）；超出範圍的畫在搭乘那天
            const own = leg.train.day;
            const day = own <= dayOf(leg.dep) && leg.arr - own * 1440 <= AXIS_END && own >= dayOf(j.dep) ? own : dayOf(leg.dep);
            let part = parts[parts.length - 1];
            if (!part || part.day !== day) parts.push(part = { day, legs: [] });
            const move = day * 1440;
            part.legs.push({ ...leg, dep: leg.dep - move, arr: leg.arr - move,
                pieces: leg.pieces.map(p => ({ ...p, pts: p.pts.map(([sid, t]) => [sid, t - move]) })) });
        });
        return parts.map(p => ({ ...p, dep: p.legs[0].dep, arr: p.legs[p.legs.length - 1].arr }));
    }

    // 全國方案 → 沿途公司的臨時組合系統，再標出行程
    async function showNationPart(part) {
        const { net, country } = nation, all = nation.stations, date = dateOf(part.day);
        const first = nameOf(part.legs[0].from), last = nameOf(part.legs[part.legs.length - 1].to);
        const slices = journeySlices(part, net.topology.segments);
        if (!slices.length) return;
        // 換到站名不同的車站：兩段之間留空白，兩個站名才都印得出來
        const segById = new Map(net.topology.segments.map(s => [s.id, s]));
        const gap = Math.max(balanceScales(slices, net.topology.segments) * 0.04, 0.5);
        slices.forEach((sl, i) => {
            const prev = slices[i - 1];
            if (prev && segById.get(prev.id).stations[prev.to].name !== segById.get(sl.id).stations[sl.from].name) sl.gap = gap;
        });
        const path = part.legs.flatMap(l => l.pieces.flatMap(p => p.pts.map(([sid]) => sid)));
        const name = `🔁 轉乘：${first} → ${last}`;
        const { given, linked } = NetworkMap.composeAlong(net, country, path, slices,
            { name, lines: slices, view_type: 'LINEAR', button_color: ['#FFB300', '#F57F17'] }, `${first} → ${last}`);
        given.start_date = date;
        modal.style.display = 'none';
        NetworkMap.setCountry(country);
        await enterSystem(`data/${country.id}/`, given);
        if (settings !== given) return;            // 載入途中又開了別的系統

        const pieces = part.legs.map(l => l.pieces.map(p => ({ ...p, pts: p.pts.map(([sid, t]) => [linked(sid), t]) })));
        // 只載入沿途公司時，合併後的主鍵可能不同 → 以上下車的站與時刻找出同一班車
        const near = (a, b) => Math.abs(a - b) <= 1.5;
        const trains = pieces.map(ps => {
            const on = ps[0].pts[0], end = ps[ps.length - 1].pts.slice(-1)[0];
            return timetable.find(train => {
                let boarded = false;
                return train.segments.some(seg => !seg.is_other && seg.s.some((sid, i) => {
                    if (sid === on[0] && near(seg.t[i * 2 + 1], on[1])) boarded = true;
                    return boarded && sid === end[0] && near(seg.t[i * 2], end[1]);
                }));
            });
        });
        const found = trains.filter(Boolean);
        present({ journey: part, nos: new Set(found.map(TransferSearch.noOf)), types: found.map(t => t.type), pieces,
            names: new Map(part.legs.flatMap(l => [l.from, l.to, ...(l.via ? [l.via.sid] : [])]).map(id => [id, all.get(id).name])) },
            given.view_presets[CUSTOM_VIEW_KEY].lines, first, last);
    }

    // 開啟只含行程路線的 view，畫面縮放到整段行程
    function present({ journey: j, nos, types, pieces, names }, lines, first, last) {
        shown = { journey: j, nos, filter: null, timetable, pieces, names };

        selectedTrain = null;
        selectedStation = null;
        updateBottomPanel(null);
        applyFilter();
        window.updateSearchInputText(`${first} ~ ${last}`);
        types.forEach(type => activeTrainTypes.add(type));
        document.querySelectorAll('#train-type-container .pill-btn').forEach(b => { if (b._updateStyle) b._updateStyle(); });

        settings.view_presets[CUSTOM_VIEW_KEY] = {
            name: `🔁 轉乘：${first} → ${last}`, lines, view_type: 'LINEAR', button_color: ['#FFB300', '#F57F17'],
        };
        modal.style.display = 'none';
        buildRouteSelector();
        handleRouteSwitch(CUSTOM_VIEW_KEY, true);

        fitToSpan(j.dep, j.arr);
    }

    // 過濾集合：只有行程的列車，或全部列車。一律用新的集合物件，isShown 才認得出是不是自己設的
    function applyFilter() {
        shown.filter = new Set(showOthers ? timetable.map(TransferSearch.noOf) : shown.nos);
        activeRouteFilterTrains = shown.filter;
        othersBtn.textContent = showOthers ? '只顯示行程列車' : '顯示其他列車';
        othersBtn.setAttribute('aria-pressed', String(showOthers));
    }

    // 方案仍在顯示中：路線過濾沒被別的操作（搜尋、Esc、✕）換掉，日期也沒變
    const isShown = () => !!shown && activeRouteFilterTrains === shown.filter && timetable === shown.timetable;

    // 由 redrawAll 呼叫：標出實際搭乘的區間、轉乘等待與上下車站
    function drawOverlay() {
        const on = isShown();
        viewBar.style.display = on ? '' : 'none';
        if (!on || currentRouteView !== CUSTOM_VIEW_KEY) return;

        const optsOf = (sid) => lookupY[sid] || [];
        const place = (sid, segId, prev) => {
            const opts = optsOf(sid);
            if (prev && opts.length > 1) {
                const near = opts.find(o => o.slices.some(s => prev.slices.includes(s)));
                if (near) return near;
            }
            return opts.find(o => o.segId === segId) || opts[0] || null;
        };
        ctx.save();
        ctx.translate(-camera.x, -camera.y + CONFIG.paddingTop);
        ctx.lineCap = ctx.lineJoin = 'round';
        const accent = isDarkMode ? '#FFB300' : '#E65100';

        const ends = shown.pieces.map(pieces => {
            let start = null, prev = null, pt = null;
            ctx.beginPath();
            pieces.forEach(({ segId, pts }) => pts.forEach(([sid, t]) => {
                const opt = place(sid, segId, prev);
                if (!opt) { prev = null; return; }
                const next = [timeToX(t), opt.y];
                if (prev) ctx.lineTo(...next); else ctx.moveTo(...next);
                start = start || next;
                prev = opt; pt = next;
            }));
            ctx.strokeStyle = accent;
            ctx.globalAlpha = 0.35;
            ctx.lineWidth = 10;
            ctx.stroke();
            ctx.globalAlpha = 1;
            return { start, end: pt };
        });

        ctx.font = "bold 14px 'GlowSans', sans-serif";
        const halo = isDarkMode ? '#000000' : '#FFFFFF';
        // 標籤放在圓點右側；會超出畫面右緣（右側站名欄）時改放左下方
        const rightEdge = camera.x + $('canvas-wrapper').clientWidth - 60;
        const text = (str, x, y) => {
            const fits = x + ctx.measureText(str).width <= rightEdge;
            ctx.textAlign = fits ? 'left' : 'right';
            if (!fits) { x -= 24; y += 10; }
            ctx.lineWidth = 4; ctx.strokeStyle = halo; ctx.strokeText(str, x, y);
            ctx.fillStyle = accent; ctx.fillText(str, x, y);
        };
        const dot = ([x, y]) => {
            ctx.beginPath(); ctx.arc(x, y, 6, 0, Math.PI * 2);
            ctx.fillStyle = halo; ctx.fill();
            ctx.lineWidth = 3; ctx.strokeStyle = accent; ctx.stroke();
        };
        const legs = shown.journey.legs, label = (sid) => (shown.names ? shown.names.get(sid) : nameOf(sid));
        ends.forEach(({ start, end }, i) => {
            const next = ends[i + 1];
            if (start && i === 0) { dot(start); text(`${formatTimeDisplay(legs[0].dep)} 上車`, start[0] + 12, start[1] - 4); }
            if (end && !next) { dot(end); text(`${formatTimeDisplay(legs[i].arr)} 抵達`, end[0] + 12, end[1] + 5); }
            if (!end || !next || !next.start) return;
            const { via, through } = legs[i + 1];
            if (through) {
                if (via) { dot(end); text(`經由 ${label(via.sid)}`, end[0] + 12, end[1] + 5); }
                return;
            }
            ctx.beginPath(); ctx.moveTo(...end); ctx.lineTo(...next.start);
            ctx.lineWidth = 3; ctx.strokeStyle = accent; ctx.setLineDash([4, 6]); ctx.stroke(); ctx.setLineDash([]);
            dot(end); dot(next.start);
            text(`${label(via ? via.sid : legs[i].to)} ${via && via.stay ? '停留' : '轉乘'} ${duration(legs[i + 1].dep - legs[i].arr)}`, next.start[0] + 12, next.start[1] + 5);
        });
        ctx.restore();
    }

    // ---------- 開關 ----------
    function sync() {
        if (sysTopology !== topology) {          // 換了系統：條件全部重來
            sysTopology = topology;
            sysTimetable = null;
            from = to = null;
            fromInput.value = toInput.value = '';
            setVias([]);
            excluded = new Set();
            shown = null;
            const now = getCurrentSystemMinutes();
            timeInput.value = formatTimeDisplay(now);
        }
        syncScope();
        if (sysTimetable !== timetable) {
            sysTimetable = timetable;
            syncDate();
            syncTypes();
            run();
        }
    }

    // when：{ date, time }，從等時圈過來時沿用那邊的出發時刻
    async function open(fromId = null, toId = null, via = [], when = null) {
        // 全國選線、全國轉乘開出來的臨時組合只有部分路段，一律查全國
        if (settings && settings.network_country) return openNation(settings.network_country, fromId, toId);
        if (!topology || !timetable.length) return;
        nation = null;
        modal.style.display = 'flex';
        sync();
        if (fromId && toId) {
            setStation('from', fromId);
            setStation('to', toId);
            setVias(via);
            if (when) {
                timeInput.value = formatTimeDisplay(when.time);
                mode = 'dep';
                modeBtns.forEach(b => b.classList.toggle('active', b.dataset.mode === mode));
                const weekend = [0, 6].includes(new Date(when.date).getDay());
                const day = settings.calendar_type === 'WEEKEND_SELECT' ? (weekend ? 'holiday' : 'weekday') : when.date;
                if (day !== currentDate) return changeDate(day);
            }
            run();
        }
        if (!from && matchMedia('(hover: hover)').matches) fromInput.focus();
    }
    const close = () => { modal.style.display = 'none'; };

    setInterval(() => {
        if (isOpen() || !worker || waiting) { idleTimer = Date.now(); return; }
        if (Date.now() - idleTimer < IDLE) return;
        worker.terminate();
        worker = null;
    }, 30000);

    // 搜尋欄的「A B」兩個關鍵字都對得上車站時，回傳 [起站, 迄站]
    function resolve(a, b) {
        const x = matchStations(a)[0], y = matchStations(b)[0];
        return x && y && x.group !== y.group ? [x, y] : null;
    }

    bindStationInput(fromInput, $('transfer-from-list'), () => from, (id) => { from = id; });
    bindStationInput(toInput, $('transfer-to-list'), () => to, (id) => { to = id; });
    addViaBtn.addEventListener('click', () => {
        setVias([...vias, { id: null, stay: 0 }]);
        vias[vias.length - 1].input.focus();
    });
    $('transfer-swap').addEventListener('click', () => {
        const [a, b] = [from, to];
        setStation('from', b);
        setStation('to', a);
        setVias([...vias].reverse());
        run();
    });
    modeBtns.forEach(b => b.addEventListener('click', () => {
        mode = b.dataset.mode;
        modeBtns.forEach(x => x.classList.toggle('active', x === b));
        sortBtns[0].textContent = mode === 'dep' ? '最早抵達' : '最晚出發';
        run();
    }));
    sortBtns.forEach(b => b.addEventListener('click', () => {
        sortBy = b.dataset.sort;
        sortBtns.forEach(x => x.classList.toggle('active', x === b));
        run();
    }));
    timeInput.addEventListener('change', run);
    mctSelect.addEventListener('change', run);
    maxSelect.addEventListener('change', run);
    dayBtns.querySelectorAll('button').forEach(b => b.addEventListener('click', () => {
        // 沿用側邊欄的平日/土休日按鈕，兩邊狀態才會一致
        const i = b.dataset.day === 'weekday' ? 0 : 1;
        document.querySelectorAll('#weekendSelectContainer .weekend-btn')[i]?.classList.add('active');
        document.querySelectorAll('#weekendSelectContainer .weekend-btn')[1 - i]?.classList.remove('active');
        changeDate(b.dataset.day);
    }));
    $('transfer-now').addEventListener('click', () => {
        if (nation) {
            const offset = nation.net.timezone_offset;
            timeInput.value = formatTimeDisplay(getCurrentSystemMinutes(offset));
            nation.date = NetworkMap.today(nation.net);
            dateInput._flatpickr.setDate(nation.date, false);
            return run();
        }
        timeInput.value = formatTimeDisplay(getCurrentSystemMinutes());
        const today = systemToday();
        const canGo = settings.calendar_type === 'WEEKDAY_BITMAP' && today !== currentDate &&
            (!datesLimited() || availableDates.includes(today));
        if (canGo) changeDate(today); else run();
    });
    mapBtn.addEventListener('click', () => {
        close();
        const pick = (done) => (nation ? NetworkMap.openNetwork(nation.country, done) : NetworkMap.pick(done));
        pick((ids) => {
            modal.style.display = 'flex';
            if (!ids) return;
            setStation('from', ids[0]);
            setStation('to', ids[1]);
            run();
        });
    });
    $('btn-transfer').addEventListener('click', () => open());
    backBtn.addEventListener('click', () => open());
    othersBtn.addEventListener('click', () => {
        if (!isShown()) return;
        showOthers = !showOthers;
        applyFilter();
        redrawAll();
    });
    modal.querySelector('.info-modal-close').addEventListener('click', close);
    modal.addEventListener('mousedown', (e) => { if (e.target === modal) close(); });
    window.addEventListener('keydown', (e) => {
        if (e.key !== 'Escape' || !isOpen()) return;
        close();
        e.stopImmediatePropagation();
    }, true);

    scopeBtns.forEach(b => b.addEventListener('click', () => switchScope(b.dataset.scope)));

    // ---------- 上一頁／下一頁（ViewHistory） ----------
    const state = () => ({ country: nation && nation.country, home: nation && nation.home, from, to,
                           via: vias.filter(v => v.id).map(({ id, stay }) => ({ id, stay })) });
    // 再打開查詢視窗；條件和結果都還在就不重查
    function resume(st) {
        const kept = st.country ? nation && nation.country === st.country : !nation && sysTopology === topology;
        if (!kept) return st.country ? openNation(st.country, st.from, st.to, st.home, st.via) : open(st.from, st.to, st.via);
        modal.style.display = 'flex';
        if (nation) syncScope(); else sync();
    }
    // 運行圖上標示的方案；班表太大，不留在歷史紀錄裡
    const shownState = () => (isShown() ? { ...shown, timetable: null, others: showOthers } : null);
    function restoreShown(st) {
        shown = st && { ...st, timetable };
        if (!st) return;
        showOthers = st.others;
        applyFilter();
    }

    return { open, openNation, reach, resolve, drawOverlay, state, resume, shownState, restoreShown };
})();

// ==========================================
// 系統啟動點 (init)
// ==========================================
async function init(systemPath, given = null, date = null) {
    ViewHistory.hold();     // 載入途中的畫面不算一步
    // 🌟 核心修正 1：日誌必須放在最頂端，確保我們知道 init 真的有動！
    
    // 🌟 修正：改用 ID 抓取，確保不受 Flatpickr 屬性變更影響
    const dateInput = document.getElementById('datePicker'); 
    if (dateInput) {
        dateInput.value = ""; 
        if (dateInput._flatpickr) {
            dateInput._flatpickr.destroy();
        }
    }
    
    // ==========================================
    // 🌟 切換系統大掃除：徹底抹除上一套系統的殘留影蹤
    // ==========================================
    if (typeof timetable !== 'undefined' && timetable.length > 0) {
        timetable.forEach(train => {
            if (train._hitPoints) train._hitPoints.length = 0; // 徹底清空舊系統的物理點
        });
    }
    
    // 重置選取狀態，避免舊系統的車站 ID 影響新系統
    selectedTrain = null;
    selectedStation = null;
    hoveredTrain = null;
    hoveredStation = null;
    
    // 清空時刻表與快取，確保重新開始
    timetable = [];
    junctionCache = {}; 
    // ==========================================

    // ==========================================
    // 🌟 新增：跨系統搜尋大掃除！
    // 確保切換系統時，自動解除路線過濾模式並清空搜尋框
    // ==========================================
    if (typeof activeRouteFilterTrains !== 'undefined') {
        activeRouteFilterTrains = null; // 解除畫布過濾
    }

    // 🌟 核心新增：徹底消滅上一個系統的歷史紀錄
    if (typeof SearchHistoryManager !== 'undefined') {
        SearchHistoryManager.clear();
    }

    const searchInput = document.getElementById('search-input');
    const searchResults = document.getElementById('search-results');
    if (searchInput) searchInput.value = '';             // 清空輸入框字體
    if (searchResults) searchResults.style.display = 'none'; // 收起下拉選單
    // ==========================================

    currentSystemPath = systemPath;

    try {
        
        let dirc_path = currentSystemPath + "json/"; // 確保路徑正確
        
        // 🌟 核心修正 2：所有的 fetch 都用 cache: 'no-cache'
        // 每次都向伺服器確認是否有新版（拿到最新資料），沒變時回 304 沿用快取，不必重新下載
        if (given) {
            settings = given;
        } else {
            const setRes = await fetch(`${dirc_path}setting.json`, { cache: 'no-cache' });
            if (!setRes.ok) throw new Error("找不到 setting.json");
            settings = JSON.parse(await setRes.text());
        }
        if (settings.timezone) settings.timezone_offset = currentTimezoneOffset(settings.timezone);


        // 偵測 train_color 是否為巢狀分組格式，並建立 _rawOrder（葉節點型別順序）
        if (settings.train_color) {
            const firstVal = Object.values(settings.train_color)[0];
            const isGrouped = firstVal && typeof firstVal === 'object' && !Array.isArray(firstVal);
            settings._trainColorGrouped = isGrouped;
            if (isGrouped) {
                // 巢狀格式：從各分組依序收集葉節點車種名稱
                settings._rawOrder = Object.values(settings.train_color).flatMap(g => Object.keys(g));
            } else {
                // 舊格式：用 Object.keys 取得順序
                settings._rawOrder = Object.keys(settings.train_color);
            }
        }

        if (settings.system_name) {
            document.title = settings.system_name + " - 運行圖";
        }

        // 國定假日清單（選用）：WEEKEND_FILE + WEEKDAY_BITMAP 系統在這些日期改讀休日檔
        holidaySet = new Set();
        if (settings.holiday_calendar) {
            try {
                const hRes = await fetch(settings.holiday_calendar, { cache: 'no-cache' });
                if (hRes.ok) holidaySet = new Set(await hRes.json());
            } catch (e) {
                console.warn("無法載入國定假日清單", settings.holiday_calendar);
            }
        }

        // 2. 載入 topology.json（組合系統則由各成員的拓樸拼成）
        if (settings.compose) {
            topology = await setupComposite(settings);
            if (settings.train_color) {
                const firstVal = Object.values(settings.train_color)[0];
                settings._trainColorGrouped = firstVal && typeof firstVal === 'object' && !Array.isArray(firstVal);
                settings._rawOrder = settings._trainColorGrouped
                    ? Object.values(settings.train_color).flatMap(g => Object.keys(g))
                    : Object.keys(settings.train_color);
            }
        } else {
            composeMembers = [];
            const topoRes = await fetch(dirc_path + 'topology.json', { cache: 'no-cache' });
            topology = await topoRes.json();
        }
        NetworkMap.load(given ? null : dirc_path); // 路網圖座標（選用檔案）不必等，載入完才顯示按鈕

        // ==========================================
        // 🌟 核心新增：單一線路防呆機制 (針對高鐵等沒有 view_presets 的系統)
        // ==========================================
        if (!settings.view_presets || Object.keys(settings.view_presets).length === 0) {
            // 如果 JSON 沒寫，我們就自己創造一個預設視角
            settings.view_presets = {
                "default_view": {
                    "name": "全線",
                    // 直接去 topology 裡面把所有的實體路線 ID 都抓進來串接
                    "lines": topology.segments.map(seg => seg.id), 
                    "view_type": "LINEAR"
                }
            };
        }

        // ==========================================
        // 🌟 3. 判斷 UI 呈現與預設日期載入策略
        // ==========================================
        const dateInput = document.getElementById('datePicker');
        let btnContainer = document.getElementById('weekendSelectContainer');

        if (settings.calendar_type === "WEEKDAY_BITMAP") {
            // 📅 情境 2 & 3 (台鐵、高鐵、新幹線)：使用月曆 UI
            
            // 隱藏平假日按鈕 (如果有的話)
            if (btnContainer) btnContainer.style.display = 'none';
            
            // 顯示並初始化月曆
            if (dateInput) {
                dateInput.style.display = '';
                dateInput.value = ""; 
                if (dateInput._flatpickr) dateInput._flatpickr.destroy();

                // 1. 先取得今天的實體日期作為預設值 (新幹線預設用這個)
                const todayStr = systemToday();
                currentDate = date || settings.start_date || todayStr;   // start_date：臨時組合指定要看的日期

                // 2. 準備 Flatpickr 的基礎設定檔 (先不要放入 enable 屬性)
                let flatpickrConfig = {
                    defaultDate: currentDate, 
                    dateFormat: "Y-m-d",
                    disableMobile: "true",
                    onChange: async function(selectedDates, dateStr, instance) {
                        await loadTimetableData(dateStr);
                    }
                };

                // 🌟 3. 「每日獨立檔案 (台鐵/高鐵)」與「單一班表 (觀光線)」都需要可選日期名單！
                if (settings.available_dates) {      // 臨時組合：各家都有班表的日期
                    availableDates = flatpickrConfig.enable = settings.available_dates;
                } else if (settings.data_fetch_strategy === "DAILY_FILE" ||
                    settings.data_fetch_strategy === "SINGLE_FILE") {
                    try {
                        const dateRes = await fetch(dirc_path + 'available_dates.json', { cache: 'no-cache' });
                        if (dateRes.ok) {
                            availableDates = await dateRes.json();
                            
                            // 重新校正預設日期 (確保停留在有資料的那天)
                            currentDate = availableDates[availableDates.length - 1];
                            if (availableDates.includes(todayStr)) currentDate = todayStr;
                            else {
                                let futureDates = availableDates.filter(d => d >= todayStr);
                                if (futureDates.length > 0) currentDate = futureDates[0];
                            }
                            if (availableDates.includes(date)) currentDate = date;
                            
                            // 更新設定檔
                            flatpickrConfig.defaultDate = currentDate;
                            flatpickrConfig.enable = availableDates; // 🌟 只有這裡才加上 enable 屬性！
                        }
                    } catch (e) {
                        console.warn("無法載入 available_dates.json，改為自由選擇日期");
                    }
                }

                // 4. 正式啟動日曆
                flatpickr(dateInput, flatpickrConfig);
            }

            // 🌟 通用營運日附註（如觀光線公休）：有 settings.calendar_note 才顯示
            let noteEl = document.getElementById('calendarNote');
            if (settings.calendar_note) {
                if (!noteEl) {
                    noteEl = document.createElement('div');
                    noteEl.id = 'calendarNote';
                    noteEl.className = 'calendar-note';
                    dateInput.parentNode.insertBefore(noteEl, dateInput.nextSibling);
                }
                noteEl.textContent = `ℹ️ ${settings.calendar_note}`;
                noteEl.style.display = '';
            } else if (noteEl) {
                noteEl.style.display = 'none';
            }

            // 啟動時載入選定的日期
            await loadTimetableData(currentDate, { redraw: false });

        } else if (settings.calendar_type === "WEEKEND_SELECT") {
            // 🔘 情境 1 (南海、近鐵等私鐵)：使用平假日切換按鈕

            // 隱藏月曆與營運日附註
            if (dateInput) {
                dateInput.style.display = 'none';
                if (dateInput._flatpickr) dateInput._flatpickr.destroy();
            }
            let noteEl = document.getElementById('calendarNote');
            if (noteEl) noteEl.style.display = 'none';

            // 建立平假日切換按鈕 UI
            if (!btnContainer) {
                btnContainer = document.createElement('div');
                btnContainer.id = 'weekendSelectContainer';
                btnContainer.className = 'weekend-btn-group';
                dateInput.parentNode.insertBefore(btnContainer, dateInput.nextSibling);
            }
            btnContainer.innerHTML = '';
            btnContainer.style.display = 'flex'; // 確保顯示

            const btnWeekday = document.createElement('button');
            btnWeekday.innerText = '平日';
            btnWeekday.className = 'weekend-btn active'; 
            
            const btnHoliday = document.createElement('button');
            btnHoliday.innerText = '土休日';
            btnHoliday.className = 'weekend-btn';

            btnWeekday.onclick = async () => {
                btnWeekday.classList.add('active'); btnHoliday.classList.remove('active');
                currentDate = 'weekday'; await loadTimetableData('weekday');
            };

            btnHoliday.onclick = async () => {
                btnHoliday.classList.add('active'); btnWeekday.classList.remove('active');
                currentDate = 'holiday'; await loadTimetableData('holiday');
            };

            btnContainer.appendChild(btnWeekday);
            btnContainer.appendChild(btnHoliday);

            // 啟動預設載入平日
            currentDate = date === 'holiday' ? 'holiday' : 'weekday';
            showDate();
            await loadTimetableData(currentDate, { redraw: false });
        } else {
            // 模式 B：單一檔案模式 (維持你原本的寫法)
            const timeRes = await fetch(dirc_path + 'timetable/timetable_20260420.json');
            timetable = await timeRes.json();
            optimizeTrainTimesForDisplay(timetable);
            interpolatePassingStations(timetable, topology);
        }
        // ==========================================

        
        buildUI();         // 建立側邊欄按鈕

        // 🌟🌟🌟 補上這一行：確保初始化時強制執行按鈕過濾！
        updateTrainTypeVisibility();

        updateBottomPanel(null); // 初始化底部面板
        setupCanvasInteractions();
        setupBottomBarScrolling();
        setupSearch();

        // ==========================================
        // 🌟 終極修復：等待 CSS 排版完全穩定！
        // 讓瀏覽器停頓 0.1 秒，確保側邊欄就定位，畫布不再被推擠
        // ==========================================
        await new Promise(resolve => setTimeout(resolve, 100));
    
        // ==========================================
        // 🌟 終極修復 2：等待「所有自訂字體」下載完畢！
        // 解決 Canvas 一開始拿不到字體，印出醜醜預設字的 Bug
        // ==========================================
        await document.fonts.ready;

        document.body.offsetHeight;

        // ==========================================
        // 🌟 核心升級：套用高畫質 Canvas 解析度
        // ==========================================
        const canvasObj = initCanvas('diaCanvas', 'canvas-wrapper');
        
        // ⚠️ 注意：如果你的全域變數叫做 ctx，請把 ctx 替換為 canvasObj.ctx
        // 假設你的全域變數是 diaCanvas 或是 canvas，這裡重新賦值給它
        const canvas = canvasObj.canvas; 
        const ctx = canvasObj.ctx; // 讓後面的 redrawAll 可以用高畫質的筆刷來畫！

        // ==========================================
        // 🌟 啟動時強制執行一次滿版校正與「時間自動置中」
        // ==========================================
        // 讓系統先算出預設路線的 loopKm（只需 drawGrid）。鏡頭還沒定位前不畫列車：
        // 此時是未縮放的全覽，整天所有班車都在畫面內，大型路線一畫就要上千毫秒。
        drawGrid(currentRouteView, 'lines');
        autoFitScale();   // 算出最完美的 Y 軸拉伸比例
        camera.y = -50;   // 把畫面推到最頂端

        let currentMinutes = getCurrentSystemMinutes();

        // 鐵道標準跨夜處理：如果是凌晨 00:00 ~ 01:59，視為圖表上的 24:00 ~ 25:59
        if (currentMinutes < 120) {
            currentMinutes += 1440;
        }

        // 🌟 通用：若「現在時刻」落在今日班表的時間範圍外（如觀光線只在白天行駛、
        //    深夜開啟時 now 落在無車時段），改以班表時間中央為視窗中心，避免開圖一片空白。
        {
            let spanMin = Infinity, spanMax = -Infinity;
            for (const tr of timetable) {
                if (tr && tr._isYesterday) continue;
                for (const seg of (tr.segments || [])) {
                    for (const tv of seg.t) {
                        if (typeof tv === 'number' && !isNaN(tv)) {
                            if (tv < spanMin) spanMin = tv;
                            if (tv > spanMax) spanMax = tv;
                        }
                    }
                }
            }
            const SPAN_MARGIN = 30;
            if (spanMax > spanMin &&
                (currentMinutes < spanMin - SPAN_MARGIN || currentMinutes > spanMax + SPAN_MARGIN)) {
                currentMinutes = Math.round((spanMin + spanMax) / 2);
            }
        }

        // 算出現在時間在畫布上的真實 X 座標
        let targetX = timeToX(currentMinutes);
        
        // 取得螢幕寬度，將鏡頭的 X 座標設定為「目標 X 減去螢幕寬度的一半」達到完美置中
        const wrapper = document.getElementById('canvas-wrapper');
        let halfScreenWidth = wrapper ? wrapper.clientWidth / 2 : canvas.width / 2;
        camera.x = targetX - halfScreenWidth;

        // --- 結束新增 ---

        clampCamera();    // 撞牆防護：確保鏡頭不會超出邊界 (例如置中後左邊或右邊露出黑底)
        redrawAll();      // 畫出拉伸後、時間對準的最終完美畫面！     

        // ==========================================
        // 🌟 5. 圖畫完了！把轉圈圈優雅地隱藏起來
        // ==========================================
        setTimeout(() => {
            const loader = document.getElementById('loading-overlay');
            if (loader) {
                loader.classList.add('hidden'); // 觸發 CSS 淡出動畫
            }

        }, 400); // 🌟 把原本的 100 改成 400 毫秒，多給手機一點時間排版

        // ==========================================
        // 🌟 終極修正：啟動前先清掉舊的計時器，再綁定返回按鈕
        // ==========================================
        startClock();

        bindHomeButton(); // 綁定返回首頁按鈕

    } catch (e) {
        console.error("載入失敗:", e);
        // 🌟 防呆體驗：如果網路斷線或資料抓錯，把轉圈圈換成錯誤提示，不要讓使用者一直等
        const loader = document.getElementById('loading-overlay');
        if (loader) {
            loader.innerHTML = `<div style="color: #FF6666; font-size: 16px; font-weight: bold;">連線異常，載入失敗！<br><span style="font-size:12px; color:#AAA;">請檢查網路或重新整理 (F5)</span></div>`;
        }
    } finally {
        ViewHistory.release();
    }
}

loadSystemMenu();
// ==========================================
// ℹ️ 關於本站 / ❓ 使用說明 彈出視窗
// ==========================================
(function setupInfoModal() {
    const modal = document.getElementById('info-modal');
    if (!modal) return;

    const open = (page) => {
        modal.querySelectorAll('.info-page').forEach(p => {
            p.style.display = p.dataset.page === page ? '' : 'none';
        });
        modal.style.display = 'flex';
        modal.querySelector('.info-modal-box').scrollTop = 0;
    };
    const close = () => { modal.style.display = 'none'; };

    // 首頁與側邊欄的 ℹ️ / ❓ 按鈕共用
    document.querySelectorAll('[data-info]').forEach(btn => {
        btn.addEventListener('click', () => open(btn.dataset.info));
    });
    modal.querySelector('.info-modal-close').addEventListener('click', close);
    // 點背景關閉（點內容框不關）
    modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
    // Esc 關閉；capture 階段先攔下，避免同時觸發運行圖的 Esc（清空選取）
    window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && modal.style.display !== 'none') {
            close();
            e.stopImmediatePropagation();
        }
    }, true);
})();

// ==========================================
// 🔗 併結：班表把併結區間只記在主車次上（はやぶさ 東京～新青森、こまち 只有 盛岡～秋田），
//   這裡算出被併結的那班車（guest）掛在主車次（host）上走的區間，給停站圖與直達圖用
//   → [{ guest, host, at: 併結／分割站名, after: 在 at 之後（併入）或之前（拆出）, segments: 主車次的那一段 }]
// ==========================================
const CoupledRuns = (() => {
    const noOf = (t) => String(t.no || t.train_no || t.id);
    const placeOf = (id) => plainName(getStationName(id));
    const flat = (train) => train.segments.flatMap((seg, k) => seg.s.map((id, i) => ({ k, i, name: placeOf(id), t: seg.t[i * 2] })));

    function list(trains) {
        const byNo = new Map(), found = [];
        const linked = trains.filter(t => t.segments && t.segments.length && (t.coupled_with || []).some(c => c.action === 'split' || c.action === 'merge'));
        linked.forEach(t => byNo.set(noOf(t), { train: t, path: flat(t) }));
        byNo.forEach(({ train: guest, path: mine }) => guest.coupled_with.forEach(c => {
            const other = (c.action === 'split' || c.action === 'merge') && byNo.get(String(c.train_id));
            if (!other || other.train === guest) return;
            const at = placeOf(c.station_id), path = other.path, here = path.findIndex(x => x.name === at);
            const after = mine[mine.length - 1].name === at;
            if (here <= 0 || path[path.length - 1].name === at || (!after && mine[0].name !== at)) return;
            // 有些車（つばさ）自己就記了併結區間
            const own = new Set(mine.map(x => `${x.name}|${x.t}`));
            if (path.filter(x => own.has(`${x.name}|${x.t}`)).length > 1) return;
            found.push({ guest, host: other.train, at, after, here, path });
        }));
        // 主車次途中先併入、後來又拆出一組車時，掛著走的只有兩站之間
        found.forEach(r => {
            const rest = found.filter(x => x.host === r.host && x.after !== r.after && (r.after ? x.here > r.here : x.here < r.here)).map(x => x.here);
            r.until = !rest.length ? (r.after ? r.path.length - 1 : 0) : r.after ? Math.min(...rest) : Math.max(...rest);
            const [a, b] = r.after ? [r.here, r.until] : [r.until, r.here];
            r.segments = r.host.segments.map((seg, k) => {
                const part = r.path.slice(a, b + 1).filter(x => x.k === k).map(x => x.i);
                if (!part.length) return null;
                const [i, j] = [part[0], part[part.length - 1] + 1];
                return { ...seg, s: seg.s.slice(i, j), t: seg.t.slice(i * 2, j * 2), v: (seg.v || []).slice(i, j) };
            }).filter(Boolean);
        });
        return found;
    }
    return { list };
})();

// ==========================================
// 🚉 停站圖：各車種在目前路線上停哪些站（由當天時刻表統計，不需另外維護）
//   符號分四級（全停／幾乎停／部分停／幾乎不停）；沒有圓＝通過；細線＝只有少數班次行駛
// ==========================================
const StopPattern = (() => {
    const $ = (id) => document.getElementById(id);
    const modal = $('stop-pattern-modal'), body = $('stop-pattern-body');
    const viewSelect = $('stop-pattern-view'), infoEl = $('stop-pattern-info');
    const MOSTLY = 0.8;        // 停靠比例：100% 全停、達到這個值是幾乎停
    const SELDOM = 0.2;        //           低於這個值是幾乎不停，介於兩者之間是部分停
    const MAJOR = 0.95;        // 行經車種的停靠比例都達到這個值 → 主要車站，站名粗體
    const RARE = 0.1;          // 行駛班次低於該車種各區間中位數的這個比例 → 細線
    const HALF_TRAINS = 10;    // 排序用：一個站間一天有這麼多班時算涵蓋一半（越大越重視班次）
    const ROW_H = 46;

    const isOpen = () => modal.style.display !== 'none';
    const el = (tag, cls, ...children) => {
        const e = document.createElement(tag);
        if (cls) e.className = cls;
        e.append(...children);
        return e;
    };
    const svg = (tag, attrs) => {
        const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
        Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
        return e;
    };
    const LEVEL_NAMES = { full: '全停', mostly: '幾乎停', part: '部分停', seldom: '幾乎不停' };
    const levelOf = (stop, run) => !stop ? 'pass' : stop === run ? 'full'
        : stop / run >= MOSTLY ? 'mostly' : stop / run >= SELDOM ? 'part' : 'seldom';
    // 停靠符號（圖與圖例共用）：空心圓／圓內一點／圓內一橫／小圓
    function stopMark(level, cx, cy, color) {
        const g = svg('g', { class: `stop-pattern-mark ${level}` });
        const small = level === 'seldom';
        g.append(svg('circle', { cx, cy, r: small ? 4.5 : 10, class: 'stop-pattern-dot', stroke: color, 'stroke-width': small ? 2 : 3.5 }));
        if (level === 'mostly') g.append(svg('circle', { cx, cy, r: 3.5, fill: color }));
        if (level === 'part') g.append(svg('line', { x1: cx - 10, x2: cx + 10, y1: cy, y2: cy, stroke: color, 'stroke-width': 4 }));
        return g;
    }
    function inkOn(hex) {
        const h = hex.replace('#', '');
        const full = h.length === 3 ? [...h].map(c => c + c).join('') : h;
        const [r, g, b] = [0, 2, 4].map(i => parseInt(full.slice(i, i + 2), 16));
        return r * 0.299 + g * 0.587 + b * 0.114 > 140 ? '#111111' : '#FFFFFF';
    }

    // 某個視圖的統計：{ stations: [{id, name}], rows: [{ type, trains, stop[], run[], link[] }] }
    //   run/stop[i]：行經／停靠第 i 站的班次數；link[i]：行駛第 i～i+1 站之間的班次數
    function collect(viewKey) {
        const preset = settings.view_presets[viewKey];
        const stations = [];
        const ownOnly = [];            // 第 i～i+1 站之間屬於 separate_track 的段 → 路段 id，只算跑在該段上的車
        getProcessedSegments(preset.lines || [], topology).forEach(d => d.stations.forEach((st, n) => {
            const last = stations[stations.length - 1];
            if (last && last.id === String(st.id)) return;
            if (n && d.separateTrack) ownOnly[stations.length - 1] = String(d.segId);
            stations.push({ id: String(st.id), name: st.name });
        }));
        const places = new Map();      // 站 id → 在圖上的位置（環狀線頭尾同站會有兩個）
        stations.forEach((st, i) => {
            if (!places.has(st.id)) places.set(st.id, []);
            places.get(st.id).push(i);
        });
        const strict = preset.strict_segments
            ? new Set(preset.lines.map(l => typeof l === 'string' ? l : l.id)) : null;

        // 併結中的車跟著主車次停的站，也算進它自己的車種（同車種的已算在主車次）
        const today = timetable.filter(t => !t._isYesterday), coupled = new Map();
        CoupledRuns.list(today).forEach(r => {
            if (r.guest.type === r.host.type) return;
            const own = coupled.get(r.guest) || { before: [], after: [] };
            own[r.after ? 'after' : 'before'].push(...r.segments);
            coupled.set(r.guest, own);
        });

        const rows = new Map();
        today.forEach(train => {
            const visits = [];         // 依序行經的圖上車站
            const more = coupled.get(train) || { before: [], after: [] };
            [...more.before, ...(train.segments || []), ...more.after].forEach(seg => {
                if (seg.is_other || (strict && !strict.has(seg.id))) return;
                seg.s.forEach((raw, i) => {
                    const id = String(raw);
                    if (!places.has(id)) return;
                    const stops = seg.v[i] !== 2, last = visits[visits.length - 1];
                    if (last && last.id === id) last.stops = last.stops || stops;   // 段與段的交會站
                    else visits.push({ id, stops, seg: String(seg.id) });
                });
            });
            // 只算真的沿著這條路線跑的區間（相鄰兩站都經過）；只是在某站交會的他線列車不列入
            const links = new Set(), passed = new Map();
            for (let k = 1; k < visits.length; k++) {
                const a = visits[k - 1], b = visits[k];
                for (const i of places.get(a.id)) for (const j of places.get(b.id)) {
                    if (Math.abs(i - j) !== 1) continue;
                    const own = ownOnly[Math.min(i, j)];
                    if (own && own !== b.seg) continue;
                    links.add(Math.min(i, j));
                    passed.set(i, passed.get(i) || a.stops);
                    passed.set(j, passed.get(j) || b.stops);
                }
            }
            if (!links.size) return;
            const type = train.type || '列車';
            if (!rows.has(type)) {
                const zero = () => new Array(stations.length).fill(0);
                rows.set(type, { type, trains: 0, stop: zero(), run: zero(), link: zero() });
            }
            const row = rows.get(type);
            row.trains++;
            links.forEach(i => row.link[i]++);
            passed.forEach((stops, i) => { row.run[i]++; if (stops) row.stop[i]++; });
        });

        // 涵蓋這條路線越多的排上面（不看停站數，快車才不吃虧）。每個站間依班次給 n/(n+10) 分再加總：
        // 班次少的分數低；班次再多，一個站間最多也只有 1 分，所以只共線一兩站的密集班次不會衝到上面
        const list = [...rows.values()];
        list.forEach(r => { r.cover = r.link.reduce((sum, n) => sum + n / (n + HALF_TRAINS), 0) / (stations.length - 1); });
        list.sort((a, b) => b.cover - a.cover || b.trains - a.trains);
        return { stations, rows: list };
    }

    function render() {
        const { stations, rows } = collect(viewSelect.value);
        infoEl.textContent = '點或指向圓點可看停靠班次';
        if (!rows.length) {
            body.replaceChildren(el('div', 'stop-pattern-empty', '這一天沒有列車行駛這條路線'));
            return;
        }
        const labelW = window.innerWidth <= 768 ? 84 : 120;
        const col = Math.floor(Math.max(34, Math.min(64, (body.clientWidth - labelW - 16) / stations.length)));
        const width = col * stations.length;
        const x = (i) => col * (i + 0.5), y = ROW_H / 2;
        const grid = el('div', 'stop-pattern-grid');
        grid.style.width = `${labelW + width}px`;

        rows.forEach(row => {
            const color = getColor(getTrainColorValue(row.type));
            const label = el('div', 'stop-pattern-label', el('b', '', row.type), el('span', '', `${row.trains} 班`));
            label.style.cssText = `width:${labelW}px;background:${color};color:${inkOn(color)}`;
            const chart = svg('svg', { width, height: ROW_H, role: 'img', 'aria-label': `${row.type}停靠站` });
            // 用中位數比較：共線區間會混入別條線的同名車種，最大值不具代表性
            const counts = row.link.filter(Boolean).sort((a, b) => a - b);
            const usual = counts[counts.length >> 1];
            const thick = (i) => row.link[i] ? (row.link[i] < usual * RARE ? 2 : 8) : 0;
            for (let i = 0; i < stations.length - 1;) {
                let j = i + 1;
                while (j < stations.length - 1 && thick(j) === thick(i)) j++;   // 同粗細的連成一條，避免接縫
                if (thick(i)) chart.append(svg('line', { x1: x(i), x2: x(j), y1: y, y2: y, stroke: color, 'stroke-width': thick(i) }));
                i = j;
            }
            stations.forEach((st, i) => {
                if (!row.run[i]) return;
                const level = levelOf(row.stop[i], row.run[i]);
                if (level !== 'pass') chart.append(stopMark(level, x(i), y, color));
                // 透明的感應區：整格都能指到
                const hit = svg('rect', { x: x(i) - col / 2, y: 0, width: col, height: ROW_H, fill: 'transparent' });
                const text = `${row.type}・${st.name}：` + (!row.stop[i] ? `${row.run[i]} 班全部通過`
                    : row.stop[i] === row.run[i] ? `${row.run[i]} 班全部停靠` : `${row.run[i]} 班中停 ${row.stop[i]} 班（${LEVEL_NAMES[level]}）`);
                const show = () => { infoEl.textContent = text; };
                hit.addEventListener('pointerenter', show);
                hit.addEventListener('click', show);
                chart.append(hit);
            });
            grid.append(el('div', 'stop-pattern-row', label, chart));
        });

        const corner = el('div', 'stop-pattern-corner');
        corner.style.width = `${labelW}px`;
        const names = el('div', 'stop-pattern-row stop-pattern-names', corner);
        stations.forEach((st, i) => {
            const passing = rows.filter(r => r.run[i]);
            const major = passing.length > 1 && passing.every(r => r.stop[i] / r.run[i] >= MAJOR);
            const name = el('div', major ? 'stop-pattern-name major' : 'stop-pattern-name', st.name);
            name.style.width = `${col}px`;
            names.append(name);
        });
        grid.append(names);
        body.replaceChildren(grid);
        body.scrollLeft = body.scrollTop = 0;
    }

    function open() {
        if (!topology || !timetable.length) return;
        viewSelect.replaceChildren(...Object.entries(settings.view_presets).map(([key, p]) => {
            const o = el('option', '', p.name);
            o.value = key;
            return o;
        }));
        viewSelect.value = currentRouteView;
        const day = { weekday: '平日', holiday: '土休日' }[currentDate] || currentDate;
        $('stop-pattern-date').textContent = `依 ${day} 時刻表統計`;
        modal.style.display = 'flex';
        render();
    }
    const close = () => { modal.style.display = 'none'; };

    modal.querySelector('.stop-pattern-legend').prepend(...Object.entries(LEVEL_NAMES).map(([level, name]) => {
        const icon = svg('svg', { width: 24, height: 24, 'aria-hidden': 'true' });
        icon.append(stopMark(level, 12, 12, 'currentColor'));
        return el('span', '', icon, name);
    }));
    $('btn-stop-pattern').addEventListener('click', open);
    viewSelect.addEventListener('change', render);
    modal.querySelector('.info-modal-close').addEventListener('click', close);
    modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
    window.addEventListener('resize', () => { if (isOpen()) render(); });
    // 只有左右可捲時，滑鼠滾輪直接左右捲
    body.addEventListener('wheel', (e) => {
        if (e.deltaX || e.shiftKey || body.scrollHeight > body.clientHeight) return;
        body.scrollLeft += e.deltaY;
        e.preventDefault();
    }, { passive: false });
    window.addEventListener('keydown', (e) => {
        if (e.key !== 'Escape' || !isOpen()) return;
        close();
        e.stopImmediatePropagation();   // 不要連運行圖的選取一起清掉
    }, true);

    return { open, collect, levelOf, inkOn };
})();

// ==========================================
// 🌳 直達圖：從某個車站不換車能到哪些站（車站面板「直達圖」按鈕）
//   每班車從本站往後的行經站疊成一棵樹，依出發方向分頁；分岔的支線拉到右欄和主線並排，
//   繞一段又會合的（台鐵山線／海線）接回主線。各站時刻是指定時刻以後出發、最早抵達的那班直達車。
//   班表省略的通過站用拓樸補上，快車與慢車才會疊在同一條路上；他社區間讀對方的拓樸，
//   沒有收錄的公司則以停站最多的列車當站序。
// ==========================================
const DirectMap = (() => {
    const $ = (id) => document.getElementById(id);
    const modal = $('direct-map-modal'), body = $('direct-map-body'), timeInput = $('direct-map-time');
    const infoEl = $('direct-map-info'), dirsEl = $('direct-map-dirs'), typesEl = $('direct-map-types');
    const NEW_DAY = 120;        // 這個時刻以前算前一個營運日的深夜（與車站面板一致）
    const REJOIN_MIN = 4;       // 支線與主線會合後還有這麼多站才接回去；更短的（成田空港）各走各的
    const MAX_DETOUR = 2;       // 只差這麼幾站的繞行（福井鉄道進出福井駅前）不另外分岔
    const MAX_LINK_GAP = 60;    // 直通、拆解、併結時前後車最多隔幾分鐘
    const RARE = 0.05;          // 班次低於這個方向的這個比例 → 細線
    const MAX_WAIT = 110;       // 右欄快空出來時，主線最多留白幾 px 等它
    const MIN_COLUMN = 20;      // 車種多時停站欄最窄縮到幾 px

    const isOpen = () => modal.style.display !== 'none';
    const esc = (s) => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
    const noOf = (t) => String(t.no || t.train_no || t.id);
    const colorOf = (type) => {
        const c = getTrainColorValue(type);
        return c ? getColor(c) : isDarkMode ? '#BBBBBB' : '#666666';
    };

    let opened = 0;             // 開啟編號：等拓樸時又開了別站，就放棄舊的
    let root = null;            // { id, name, key }
    let rides = [];             // 每次從本站搭車：{ id, type, train, dep, seq: 之後依序行經的站 }
    let pick = null, dir = null, tree = null, tips = [], chosen = null;
    let hidden = [];            // 停站欄放不下而沒列出的車種

    // ---- 他社區間的站序 ----
    const graphs = new Map();   // system_path → Promise<站名 → (相鄰站名 → km)>
    function loadGraph(path) {
        if (!graphs.has(path)) graphs.set(path, (async () => {
            try {
                const res = await fetch(`${path}json/topology.json`, { cache: 'no-cache' });
                if (!res.ok) return null;
                const graph = new Map();
                const join = (a, b, km) => {
                    if (!graph.has(a)) graph.set(a, new Map());
                    graph.get(a).set(b, Math.min(km, graph.get(a).get(b) ?? Infinity));
                };
                (await res.json()).segments.forEach(seg => seg.stations.forEach((st, i, all) => {
                    if (!i) return;
                    const a = plainName(all[i - 1].name), b = plainName(st.name);
                    const km = Math.abs(st.km - all[i - 1].km) || 0.5;
                    join(a, b, km);
                    join(b, a, km);
                }));
                return graph;
            } catch (e) {
                graphs.delete(path);    // 下次開啟再試
                return null;
            }
        })());
        return graphs.get(path);
    }

    // 兩站之間最短路上的站（不含頭尾）；到不了傳回 null
    function between(graph, a, b) {
        if (!graph.has(a) || !graph.has(b)) return null;
        if (graph.get(a).has(b)) return [];
        const cost = new Map([[a, 0]]), prev = new Map(), done = new Set();
        for (;;) {
            let at = null;
            cost.forEach((c, n) => { if (!done.has(n) && (at === null || c < cost.get(at))) at = n; });
            if (at === null) return null;
            if (at === b) break;
            done.add(at);
            graph.get(at).forEach((km, n) => {
                if (cost.get(at) + km >= (cost.get(n) ?? Infinity)) return;
                cost.set(n, cost.get(at) + km);
                prev.set(n, at);
            });
        }
        const path = [];
        for (let n = prev.get(b); n !== a; n = prev.get(n)) path.unshift(n);
        return path;
    }

    // ---- 列車 → 依序行經的站 ----
    // 傳回 (train) → [{ key, name, co, stop, board, arr, dep }]；通過站只有 key、name、co。
    // key 是站名；他社區間裡與自家車站同名的另一站加上公司名（池袋@東京メトロ），比對接續點時只看站名
    const isAt = (x, plain) => plainName(x.name) === plain;
    function createReader(loaded) {
        const names = new Map(), order = new Map(), areas = new Map();     // areas：站名 → 地區（境外…）
        topology.segments.forEach(seg => {
            seg.stations.forEach(st => { if (st.area) areas.set(st.name, st.area); });
            const idx = new Map();
            seg.stations.forEach((st, i) => {
                if (!names.has(String(st.id))) names.set(String(st.id), st.name);
                if (!idx.has(String(st.id))) idx.set(String(st.id), i);
            });
            if (!order.has(String(seg.id))) order.set(String(seg.id), { stations: seg.stations, idx });
        });
        const nameOf = (id) => names.get(String(id)) || String(id);
        const companyOf = (seg) => {
            if (seg.is_other) return seg.system_name || String(seg.id).replace(/^other_/, '');
            const member = composeMembers.find(m => String(seg.id).startsWith(`${m.key}/`));
            return member ? member.name : settings.system_name || '';
        };

        // 沒有拓樸可查的他社區間：兩站之間停最多站的那班車怎麼走
        const observed = new Map();
        timetable.forEach(train => (train.segments || []).forEach(seg => {
            if (!seg.is_other || loaded.get(seg.system_path)) return;
            const list = seg.s.map(id => plainName(nameOf(id)));
            for (let i = 0; i < list.length; i++) for (let j = i + 2; j < list.length; j++) {
                const mid = list.slice(i + 1, j);
                if ((observed.get(`${list[i]}|${list[j]}`) || []).length < mid.length) observed.set(`${list[i]}|${list[j]}`, mid);
                if ((observed.get(`${list[j]}|${list[i]}`) || []).length < mid.length) observed.set(`${list[j]}|${list[i]}`, [...mid].reverse());
            }
        }));

        const routes = new Map();
        function skipped(seg, i) {      // 第 i-1 與第 i 站之間省略的站名
            const a = seg.s[i - 1], b = seg.s[i];
            const key = `${seg.is_other ? seg.system_path || '' : seg.id}|${a}|${b}`;
            if (routes.has(key)) return routes.get(key);
            let list = [];
            if (seg.is_other) {
                const x = plainName(nameOf(a)), y = plainName(nameOf(b)), graph = loaded.get(seg.system_path);
                list = (graph && between(graph, x, y)) || observed.get(`${x}|${y}`) || [];
            } else {
                const line = order.get(String(seg.id));
                const from = line ? line.idx.get(String(a)) : undefined, to = line ? line.idx.get(String(b)) : undefined;
                if (from !== undefined && to !== undefined) {
                    const st = line.stations, last = st.length - 1;
                    // 環狀線（山手線）頭尾是同一站 → 走比較近的那一邊
                    const loop = last > 2 && String(st[0].id) === String(st[last].id) ? last : 0;
                    const step = Math.sign(to - from) * (loop && Math.abs(to - from) > loop / 2 ? -1 : 1);
                    const next = (k) => (loop ? (k + step + loop) % loop : k + step);
                    if (from !== to) for (let k = next(from); k !== to; k = next(k)) list.push(st[k].name);
                }
            }
            routes.set(key, list);
            return list;
        }

        // 他社區間的站與自家車站同名時，預設是另一站（東京メトロ的池袋不是西武池袋、大阪的九条不是橿原線的九条）。
        // 以下算同一站：該公司的區間有用自家站碼記過它（境界站）；它接著自家區間；
        // 或連續兩個同名站在自家路線上也相鄰（與北総線共用軌道的成田スカイアクセス）
        const ownNames = new Set([...names.values()].map(plainName)), adjacent = new Set(), shared = new Set();
        topology.segments.forEach(seg => seg.stations.forEach((st, i, all) => {
            if (!i) return;
            const a = plainName(all[i - 1].name), b = plainName(st.name);
            adjacent.add(`${a}|${b}`).add(`${b}|${a}`);
        }));
        const keyOf = (seg, name) => {
            const plain = plainName(name), co = seg.is_other ? companyOf(seg) : '';
            return co && ownNames.has(plain) && !shared.has(`${co}|${plain}`) ? `${plain}@${co}` : plain;
        };
        timetable.forEach(train => (train.segments || []).forEach((seg, k, segs) => {
            if (!seg.is_other) return;
            const co = companyOf(seg), last = seg.s.length - 1;
            const same = (name) => shared.add(`${co}|${name}`);
            const nextTo = (other, end) => other && !other.is_other && plainName(nameOf(other.s[end ? other.s.length - 1 : 0]));
            let prev = null;
            seg.s.forEach((id, i) => {
                const name = plainName(nameOf(id));
                if (names.has(String(id)) || (i === 0 && nextTo(segs[k - 1], true) === name) || (i === last && nextTo(segs[k + 1], false) === name)) same(name);
                [...(i ? skipped(seg, i).map(plainName) : []), name].forEach(at => {
                    if (!ownNames.has(at)) return;
                    if (prev && adjacent.has(`${prev}|${at}`)) { same(prev); same(at); }
                    prev = at;
                });
            });
        }));

        const cache = new Map();
        return (train) => {
            if (cache.has(train)) return cache.get(train);
            const out = [];
            (train.segments || []).forEach(seg => {
                const co = companyOf(seg), last = out[out.length - 1];
                // 跨午夜的車換到下一段時，時刻可能又從 0 起算 → 接續前一段
                const shift = last && seg.t[0] < last.arr - 300 ? 1440 : 0;
                seg.s.forEach((id, i) => {
                    const mid = i ? skipped(seg, i) : [];
                    mid.forEach(name => out.push({ key: keyOf(seg, name), name, co: areas.get(name) || co, stop: false }));
                    const jump = i > 0 && !!seg.is_other && !mid.length;    // 中間可能還有查不到的站
                    const name = nameOf(id), key = keyOf(seg, name), v = seg.v ? seg.v[i] : 0;
                    const arr = seg.t[i * 2] + shift, dep = seg.t[i * 2 + 1] + shift;
                    const prev = out[out.length - 1];
                    if (!i && prev && isAt(prev, plainName(name))) {       // 段與段的交會站
                        prev.stop = prev.stop || v !== 2;
                        prev.board = prev.board || (v !== 2 && v !== 3);
                        prev.dep = Math.max(prev.dep, dep);
                    } else out.push({ key, name, co: areas.get(name) || co, stop: v !== 2, board: v !== 2 && v !== 3, arr, dep, jump });
                });
            });
            cache.set(train, out);
            return out;
        };
    }

    // ---- 從本站出發的每一次搭乘 ----
    function collect(loaded) {
        const read = createReader(loaded), byNo = new Map();
        const trains = timetable.filter(t => !t._isYesterday && t.segments && !t.tour_only);
        trains.forEach(t => { if (!byNo.has(noOf(t))) byNo.set(noOf(t), t); });

        // 不必下車就能坐到的下一班：{ i: 本車第幾站, next, j: 接到對方第幾站 }
        const linksOf = (train) => {
            const mine = read(train), end = mine.length - 1, out = [];
            (train.coupled_with || []).forEach(c => {
                const next = byNo.get(String(c.train_id));
                if (!next || next === train || c.action === 'direct_from') return;
                const theirs = read(next);
                if (theirs.length < 2) return;
                // 兩班都記了併結區間（つばさ 與 やまびこ）：是並排在走，不是接續
                if (c.action !== 'direct') {
                    const times = new Set(theirs.filter(x => x.stop).map(x => `${x.key}|${x.arr}`));
                    if (mine.filter(x => x.stop && times.has(`${x.key}|${x.arr}`)).length > 1) return;
                }
                let i = end, j = 0;
                if (!isAt(mine[end], plainName(theirs[0].name))) {
                    if (c.action !== 'split' && c.action !== 'merge') return;
                    const at = plainName(getStationName(c.station_id));
                    i = mine.findIndex(x => isAt(x, at));
                    j = theirs.findIndex(x => isAt(x, at));
                    if (i < 0 || j < 0 || (i !== end && j !== 0)) return;    // 併入別車，或由本車拆出
                }
                const gap = theirs[j].dep - mine[i].arr;
                if (gap >= 0 && gap <= MAX_LINK_GAP && j < theirs.length - 1) out.push({ i, next, j });
            });
            return out;
        };

        const joined = new Map();       // 主車次 → 途中併入、一起走到終點的別種車
        CoupledRuns.list(trains).forEach(r => {
            if (!r.after || r.until < r.path.length - 1 || r.guest.type === r.host.type) return;
            joined.set(r.host, [...(joined.get(r.host) || []), r]);
        });

        const list = [];
        let id = 0;
        // who：{ type, train: 在本站上的車, as: 坐的那一節自己的車次, guest: 併結中不是主車次的那班 }
        function follow(who, train, from, seq, seen) {
            const stops = read(train), links = linksOf(train).filter(l => !seen.has(l.next));
            for (let i = from; i < stops.length; i++) {
                if (stops[i].key === root.key) {        // 繞一圈回到本站：後面的下次再搭
                    if (seq.length) list.push({ ...who, id, seq, looped: true });
                    return;
                }
                seq.push(stops[i]);
                const here = links.filter(l => l.i === i);
                const last = i === stops.length - 1;
                here.forEach((l, k) => {
                    if (last && k === 0) return;
                    // 途中拆出去的車：坐在那幾節車廂，車種算它自己的
                    follow(activeTrainTypes.has(l.next.type) ? { ...who, type: l.next.type, as: l.next, guest: true } : who, l.next, l.j + 1, [...seq], new Set([...seen, l.next]));
                });
                if (last && here.length) {
                    follow(who, here[0].next, here[0].j + 1, seq, new Set([...seen, here[0].next]));
                    return;
                }
            }
            if (seq.length) list.push({ ...who, id, seq });
        }
        for (const train of trains) {
            const active = activeTrainTypes.has(train.type);
            if (!active && !(train.coupled_with || []).some(c => c.action === 'split' || c.action === 'merge')) continue;
            if (!train.segments.some(seg => seg.s.some(s => String(s) === root.id))) continue;
            const stops = read(train), who = { type: train.type, train, as: train };
            stops.forEach((st, i) => {
                if (st.key !== root.key || !st.board) return;
                const before = list.length;
                id++;
                if (i === stops.length - 1) {           // 本站是換車次的地方，直通後段才是要坐的
                    const l = linksOf(train).find(x => x.i === i);
                    // 後段若自己也停本站，會以它自己的車次列入
                    if (!l || read(l.next)[l.j].board) return;
                    follow(who, l.next, l.j + 1, [], new Set([train, l.next]));
                } else {
                    follow(who, train, i + 1, [], new Set([train]));
                    (joined.get(train) || []).forEach(({ guest, at }) => {
                        if (!activeTrainTypes.has(guest.type) || stops.findIndex(x => isAt(x, at)) > i) return;
                        id++;
                        follow({ type: guest.type, train, as: guest, guest: true }, train, i + 1, [], new Set([train, guest]));
                    });
                }
                for (let k = before; k < list.length; k++) list[k].dep = Math.floor(st.dep);
                // 主車次的車種沒勾選：只留掛在它上面、有勾選的車
                if (!active) list.push(...list.splice(before).filter(r => r.guest));
            });
        }
        return list;
    }

    // ---- 疊成樹 ----
    const total = (counts) => Object.values(counts).reduce((a, b) => a + b, 0);
    const add = (counts, type, n = 1) => { counts[type] = (counts[type] || 0) + n; };
    const settle = (node) => { while (node.to) node = node.to; return node; };
    const byRuns = (node) => node.k.sort((a, b) => total(b.r) - total(a.r));

    function buildTree(list) {
        const make = (st, p) => ({ key: st.key, name: st.name, co: st.co, p, k: [], r: {}, s: {}, e: 0, jump: true });
        const top = make({ key: root.key, name: root.name, co: '' }, null);
        list.forEach(ride => {
            let node = top;
            const tag = `${ride.id}|${ride.type}`;      // 途中拆開的車，共同走的區間只算一次
            ride.at = [];
            ride.seq.forEach((st, i) => {
                let next = node.k.find(c => c.key === st.key);
                if (!next) node.k.push(next = make(st, node));
                node = next;
                node.jump = node.jump && !!st.jump;
                const fresh = node.tag !== tag;
                node.tag = tag;
                if (fresh) add(node.r, ride.type);
                if (st.stop && fresh) add(node.s, ride.type);
                if (st.stop) ride.at.push([node, Math.floor(st.arr)]);
                if (i === ride.seq.length - 1 && !ride.looped) node.e++;
            });
        });
        rejoin(top, true);
        flat(top).forEach(n => { if (n.join) (n.join = settle(n.join)).keep = true; });
        top.k.forEach(c => { c.way = c.key; });      // 方向以緊鄰本站的站為準；那站通過不停時會被 tidy 略去
        tidy(top);
        return top;
    }

    function absorb(node, other) {      // other 併入同名的 node
        other.to = node;
        Object.entries(other.r).forEach(([t, n]) => add(node.r, t, n));
        Object.entries(other.s).forEach(([t, n]) => add(node.s, t, n));
        node.e += other.e;
        node.join = node.join || other.join;
        node.keep = node.keep || other.keep;
        other.k.forEach(c => {
            const same = node.k.find(x => x.key === c.key);
            if (same) absorb(same, c);
            else { c.p = node; node.k.push(c); }
        });
    }
    const flat = (node, out = []) => {      // 整棵子樹，班次多的路先走
        out.push(node);
        byRuns(node).forEach(c => flat(c, out));
        return out;
    };
    const heightOf = (node) => 1 + Math.max(0, ...node.k.map(heightOf));

    // 兩條路在 a、b（同一站）相遇後是不是走同一條路。只是交叉（中央線與山手線在代々木、新宿）
    // 或反向繞圈的，後面沒有共同的站，不算會合
    function sameWay(a, b) {
        const mine = new Set(flat(a).map(x => x.key)), theirs = new Set(flat(b).map(x => x.key));
        const shared = [...mine].filter(k => theirs.has(k)).length;
        return heightOf(b) >= REJOIN_MIN && (shared > 1 || mine.size === 1);
    }

    // 同一個分岔點的兩條路後來又會合 → 會合站以後併成一條，支線末端以 join 指向會合站
    function rejoin(node, isRoot) {
        const merge = (main, side) => {
            const line = new Map();
            flat(main).forEach(x => { if (!line.has(x.key)) line.set(x.key, x); });
            for (const meet of flat(side)) {
                const target = line.get(meet.key);
                if (!target) continue;
                if (meet === side) {
                    const skipped = [];
                    for (let x = target.p; x !== node; x = x.p) skipped.push(x);
                    // 站序不明、只少繞一小段，或之後走同一條路的快車（高崎線從東京直接到上野）→ 中間算通過。
                    // 其他情況是真的相鄰站（環狀線的另一個方向），各走各的
                    if (!side.jump && (isRoot || skipped.length > MAX_DETOUR) && !sameWay(meet, target)) continue;
                    skipped.forEach(x => Object.entries(side.r).forEach(([t, n]) => add(x.r, t, n)));
                } else {
                    if (isRoot || !sameWay(meet, target)) continue;
                    if (target === main) return false;      // main 才是直接跳到會合站的那條 → 對調再併
                    // 支線在會合站之前還有別的分岔時，主幹仍是往會合站的那條
                    meet.p.join = target;
                    target.keep = true;
                }
                meet.p.k.splice(meet.p.k.indexOf(meet), 1);
                absorb(target, meet);
                return true;
            }
            return false;
        };
        const once = () => {
            byRuns(node);
            for (let i = 0; i < node.k.length; i++) for (let j = i + 1; j < node.k.length; j++) {
                if (merge(node.k[i], node.k[j]) || merge(node.k[j], node.k[i])) return true;
            }
            return false;
        };
        while (once());
        node.k.forEach(c => rejoin(c, false));
    }

    // 沒有車停、也不是分岔或會合點的站不列
    function tidy(node) {
        node.k = node.k.map(c => {
            const way = c.way;
            while (!total(c.s) && c.k.length === 1 && !c.keep && !c.join) c = c.k[0];
            c.way = way;
            c.p = node;
            return c;
        });
        byRuns(node).forEach(tidy);
    }

    // ---- 時刻 ----
    function startTime() {
        const [h, m] = (timeInput.value || '0:0').split(':').map(Number);
        const t = h * 60 + m;
        return t < NEW_DAY ? t + 1440 : t;
    }
    // 各站最早抵達的一班；同時抵達取晚出發的，併結中的兩班取主車次
    function earliest(list) {
        const from = startTime(), best = new Map();
        list.forEach(ride => {
            if (ride.dep < from) return;
            ride.at.forEach(([node, arr]) => {
                node = settle(node);
                const b = best.get(node);
                if (!b || arr < b.arr || (arr === b.arr && (ride.dep > b.dep || (ride.dep === b.dep && b.ride.guest && !ride.guest)))) best.set(node, { arr, dep: ride.dep, ride });
            });
        });
        return best;
    }

    // ---- 畫面 ----
    const isMajor = (n, all) => n.e >= Math.max(5, all * RARE);
    // 班次最多的終點＋最遠的主要終點。繞圈後從另一頭也到得了的終點（山手線的大崎）分不出方向，
    // 有別的主要終點可用時就不用它
    function labelOf(section, _, sections) {
        const all = total(section.r), ends = new Map(), others = new Map();
        const pathTo = (n) => { const keys = []; for (let x = n.p; x && x.p; x = x.p) keys.push(x.key); return keys; };
        sections.forEach(s => { if (s !== section) flat(s).forEach(n => { if (n.e) others.set(n.name, [...(others.get(n.name) || []), ...pathTo(n)]); }); });
        // 沿途有共同的站（山線與海線往基隆）就不是從另一頭繞來的
        const isOwn = (n) => !others.has(n.name) || pathTo(n).some(k => others.get(n.name).includes(k));
        (function walk(n, depth) {
            if (n.e) {
                const end = ends.get(n.name) || { name: n.name, runs: 0, far: 0, own: isOwn(n) };
                end.runs += n.e;
                if (isMajor(n, all)) end.far = Math.max(end.far, depth);
                ends.set(n.name, end);
            }
            n.k.forEach(c => walk(c, depth + 1));
        })(section, 1);
        const ranked = [...ends.values()].sort((a, b) => b.runs - a.runs), own = ranked.filter(e => e.own);
        const list = own.length && own[0].runs >= Math.max(5, all * 0.1) ? own : ranked;
        const far = list.reduce((a, b) => (b.far >= a.far ? b : a), { far: 1, name: '' });
        return [...new Set([list[0] && list[0].name, far.name].filter(Boolean))].join('・') || section.name;
    }

    function mark(x, y, stop, run, color, big = 7.5) {
        const level = StopPattern.levelOf(stop, run);
        if (level === 'pass') return '';
        const dot = (r, w) => `<circle cx="${x}" cy="${y}" r="${r}" class="stop-pattern-dot" stroke="${color}" stroke-width="${w}"/>`;
        if (level === 'seldom') return dot(3.5, 2);
        return dot(big, 3) + (level === 'mostly' ? `<circle cx="${x}" cy="${y}" r="${big > 7 ? 2.6 : 2}" fill="${color}"/>`
            : level === 'part' ? `<path d="M${x - big} ${y}h${big * 2}" stroke="${color}" stroke-width="3"/>` : '');
    }

    // 各站的位置。支線從分岔處拉到右欄；右欄正被佔用，或支線自己再分岔時，縮排列在下面。
    // 右欄讓給主要的支線（車次×站數）：被較小的支線佔住時，那條改成縮排再排一次，要接回主線的改用文字註明
    const weightOf = (node) => flat(node).reduce((sum, n) => sum + total(n.r), 0);
    function arrange(section) {
        const inline = new Set(), noted = new Set();
        for (;;) {
            const plan = tryArrange(section, inline, noted);
            if (!plan.demote) return plan;
            inline.add(plan.demote);
            flat(plan.demote).forEach(n => { if (n.join) noted.add(n); });
        }
    }
    function tryArrange(section, inline, noted) {
        const all = total(section.r), items = [], placed = new Map(), depth = [0, 0];
        let right = 0, bottom = 0, holder = null, demote = null;
        (function place(n, col, lane, y, from, gap) {
            for (;;) {
                const cap = n.co && n.co !== (from ? from.n.co : root.co);
                const joins = items.filter(it => it.n.join === n && !noted.has(it.n));
                if (joins.length) y = Math.max(y, ...joins.map(it => it.y + it.h / 2)) + 18;
                if (col === 0 && joins.some(it => it.col)) right = y;      // 支線接回來了，右欄空出來
                if (cap) y += 20;
                const h = isMajor(n, all) ? 34 : 26;
                const it = { n, col, lane, from, h, y: y + h / 2, gap, cap, joins };
                items.push(it);
                placed.set(n, it);
                depth[col] = Math.max(depth[col], lane);
                y += h;
                bottom = Math.max(bottom, y);
                const sides = n.k.slice(1);
                const lead = col ? null : sides.filter(s => !inline.has(s)).sort((a, b) => weightOf(b) - weightOf(a))[0];
                if (lead) {
                    if (right > y && right - y <= Math.min(MAX_WAIT, flat(lead).length * 26)) y = right;
                    if (right <= y) {
                        holder = lead;
                        right = place(lead, 1, 0, y + 18, it, y + 9) + 14;
                        // 還要接回主線的支線，接回去之前右欄都留給它
                        if (items.some(x => x.col && x.n.join && !noted.has(x.n) && !placed.has(x.n.join))) right = Infinity;
                        sides.splice(sides.indexOf(lead), 1);
                        y += 18;
                    } else if (weightOf(holder) < weightOf(lead)) demote = demote || holder;
                }
                for (const side of sides) y = place(side, col, lane + 1, y, it, 0);
                if (n.join && (placed.has(n.join) || noted.has(n))) {
                    it.note = y;
                    y += 20;
                    bottom = Math.max(bottom, y);
                }
                if (!n.k.length) return y;
                from = it;
                n = n.k[0];
                gap = 0;
            }
        })(section, 0, 0, 6, null, 0);
        return { items, depth, bottom, demote };
    }

    function draw(section, best) {
        const all = total(section.r), narrow = window.innerWidth < 600;
        const { items, depth, bottom } = arrange(section);

        const two = items.some(it => it.col), avail = body.clientWidth;
        const x0 = narrow ? 16 : 28, step = narrow ? 12 : 20, off = narrow ? 11 : 18;
        // 站名欄依最長的站名，有上限；太長的字會縮小或折行
        const sizeOf = (n) => (isMajor(n, all) ? 19 : n.e ? 16 : 14);
        const nameMax = narrow ? (two ? 74 : 134) : 180;
        const nameWs = [0, 1].map(c => Math.min(nameMax, Math.max(60, ...items.filter(it => it.col === c).map(it => Math.ceil([...it.n.name].length * sizeOf(it.n) * 0.96)))));
        const depW = narrow ? (two ? 37 : 42) : 52, timeW = depW + (narrow ? (two ? 42 : 46) : 52);
        const kinds = pick ? [] : Object.keys(section.r).sort((a, b) => section.r[b] - section.r[a]);
        let types = [0, 1].map(c => kinds.filter(t => items.some(it => it.col === c && it.n.r[t])));
        let colW = narrow ? 24 : 30;
        const width = (c) => x0 + depth[c] * step + off + nameWs[c] + timeW + 10 + types[c].length * colW;
        const need = () => (two ? width(0) + width(1) + (narrow ? 0 : 24) : width(0) + 4);
        // 停站欄放不下：先縮窄，再從班次最少的車種開始不列（手機沒有餘地，只留時刻）
        while (!narrow && need() > avail && colW > MIN_COLUMN) colW--;
        hidden = [];
        if (narrow && need() > avail) types = [[], []];
        while (types.flat().length && need() > avail) {
            const least = kinds.filter(t => types.flat().includes(t)).pop();
            hidden.unshift(least);
            types = types.map(list => list.filter(t => t !== least));
        }
        const base = (c) => (c ? Math.max(narrow ? avail / 2 : 0, width(0) + (narrow ? -6 : 24)) : 0);
        // 手機上支線縮排較多時，收窄站名欄（字跟著縮小）
        while (narrow && two && base(1) + width(1) - 8 > avail && nameWs[1] > 46) {
            nameWs[1]--;
            if (width(0) - 6 > avail / 2) nameWs[0]--;
        }
        const laneX = (c, l) => base(c) + x0 + l * step, nameX = (c) => laneX(c, depth[c]) + off;
        const depX = (c) => nameX(c) + nameWs[c] + depW, arrX = (c) => nameX(c) + nameWs[c] + timeW;
        const typeX = (c, j) => arrX(c) + 10 + colW * (j + 0.5);
        const W = Math.ceil(two ? base(1) + width(1) - (narrow ? 8 : 0) : width(0) + 4);
        const track = pick ? colorOf(pick) : 'var(--direct-track)';
        const sub = 'class="direct-map-sub"';

        // 欄名固定在上緣；車種名稱超過兩個字就直排
        const longest = Math.min(6, Math.max(0, ...types.flat().map(t => [...t].length)));
        const headH = longest > 2 ? longest * 12 + 14 : 28;
        let head = '', texts = '', lines = '', rows = '';
        (two ? [0, 1] : [0]).forEach(c => {
            head += `<text ${sub} x="${depX(c)}" y="${headH - 8}" text-anchor="end" font-size="12">上車</text><text ${sub} x="${arrX(c)}" y="${headH - 8}" text-anchor="end" font-size="12">抵達</text>`;
            types[c].forEach((t, j) => {
                const color = colorOf(t), label = [...t].slice(0, 6).join('');
                const at = longest > 2 ? `x="${typeX(c, j)}" y="7" style="writing-mode:vertical-rl;fill:${StopPattern.inkOn(color)}"`
                    : `x="${typeX(c, j)}" y="19" text-anchor="middle" style="fill:${StopPattern.inkOn(color)}"`;
                head += `<rect x="${typeX(c, j) - colW / 2 + 1}" y="3" width="${colW - 2}" height="${headH - 6}" rx="4" fill="${color}"/><text ${at} font-size="${narrow ? 10.5 : 12}" font-weight="bold">${esc(label)}</text>`;
            });
        });

        const link = (d, node) => `<path d="${d}" fill="none" stroke="${track}" stroke-width="${total(node.r) < all * RARE ? 2.5 : 6}"/>`;
        items.forEach(it => {
            const { n, col, from, y, h } = it, x = laneX(col, it.lane), g = it.gap;
            const px = from ? laneX(from.col, from.lane) : x, py = from ? from.y : 0, across = from && from.col !== col;
            lines += link(across ? `M${px} ${py}V${g - 8}Q${px} ${g} ${px + 8} ${g}H${x - 8}Q${x} ${g} ${x} ${g + 8}V${y}`
                : px === x ? `M${x} ${py}V${y}` : `M${px} ${py}V${y - 26}C${px} ${y - 10} ${x} ${y - 20} ${x} ${y}`, n);
            it.joins.forEach(j => {        // 支線接回主線
                const jx = laneX(j.col, j.lane), jy = y - h / 2 - (it.cap ? 20 : 0) - 9;
                lines += link(`M${jx} ${j.y}V${jy - 8}Q${jx} ${jy} ${jx - 8} ${jy}H${x + 8}Q${x} ${jy} ${x} ${jy + 8}V${y}`, j.n);
            });
            types[col].forEach((t, j) => {
                if (!n.r[t] || across || (from && !from.n.r[t])) return;
                const apart = from && y - py > 70;      // 中間隔著縮排的支線
                lines += `<path d="M${typeX(col, j)} ${py}V${y}" stroke="${colorOf(t)}" stroke-width="${apart ? 1.5 : 5}" ${apart ? 'stroke-dasharray="2 4"' : ''}/>`;
            });
            if (it.note) texts += `<text ${sub} x="${nameX(col)}" y="${it.note + 13}" font-size="12">之後接 ${esc(n.join.name)}</text>`;
            if (it.cap) texts += `<text ${sub} x="${nameX(col)}" y="${y - h / 2 - 5}" font-size="12">以下 ${esc(n.co)}</text>`;

            const b = best.get(n), major = isMajor(n, all), chars = [...n.name], half = Math.ceil(chars.length / 2);
            const nameW = nameWs[col], fit = Math.min(sizeOf(n), nameW / chars.length * 1.06), cut = fit < 11;
            const size = cut ? Math.min(12, nameW / half) : fit;
            const stops = total(n.s);
            let s = pick && !n.e ? mark(x, y, stops, total(n.r), track)
                : `<circle cx="${x}" cy="${y}" r="${major ? 8 : n.e ? 6 : 4.5}" fill="${n.e ? track : 'var(--panel-bg)'}" stroke="${track}" stroke-width="2.5"/>`;
            s += `<text x="${nameX(col)}" y="${cut ? y - 2 : y + size * 0.36}" font-size="${size}" ${n.e ? 'font-weight="bold"' : sub}>` +
                (cut ? `${esc(chars.slice(0, half).join(''))}<tspan x="${nameX(col)}" dy="${size}">${esc(chars.slice(half).join(''))}</tspan>` : esc(n.name)) + '</text>';
            if (b) {
                const color = colorOf(b.ride.type);
                s += `<text x="${depX(col)}" y="${y + 5}" text-anchor="end" font-size="${narrow ? 13 : 14}" style="fill:${color}">${formatTimeDisplay(b.dep)}</text>` +
                    `<text x="${arrX(col)}" y="${y + 5}" text-anchor="end" font-size="${narrow ? 14 : 15}" font-weight="bold" style="fill:${color}">${formatTimeDisplay(b.arr)}</text>`;
            } else s += `<text ${sub} x="${arrX(col)}" y="${y + 5}" text-anchor="end" font-size="14">${stops ? '—' : '通過'}</text>`;
            types[col].forEach((t, j) => { s += mark(typeX(col, j), y, n.s[t] || 0, n.r[t] || 0, colorOf(t), Math.min(7.5, colW * 0.29)); });
            tips.push({ n, b });
            const left = base(col), right = two && !col ? base(1) : W;
            rows += `<g class="direct-map-row${b ? '' : ' off'}${chosen === n.key ? ' chosen' : ''}" data-i="${tips.length - 1}"><rect x="${left}" y="${y - h / 2}" width="${right - left}" height="${h}"/>${s}</g>`;
        });
        return `<div class="direct-map-head" style="width:${W}px"><svg width="${W}" height="${headH}">${head}</svg></div>` +
            `<svg width="${W}" height="${bottom + 12}" role="img" aria-label="直達車站">${lines}${texts}${rows}</svg>`;
    }

    const button = (text, pressed, onClick, color) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = text;
        b.setAttribute('aria-pressed', String(pressed));
        if (color) { b.style.setProperty('--c', color); b.style.setProperty('--k', StopPattern.inkOn(color)); }
        b.addEventListener('click', onClick);
        return b;
    };

    const shown = () => (pick ? rides.filter(r => r.type === pick) : rides);
    function rebuild() {                // 換車種時重疊一次：只剩那個車種走的路
        tree = buildTree(shown());
        render();
    }
    function render(keepScroll) {
        tips = [];
        infoEl.textContent = '';
        const sections = tree.k;
        if (!sections.length) {
            dirsEl.replaceChildren();
            typesEl.replaceChildren();
            body.innerHTML = '<div class="stop-pattern-empty">這一天沒有從這裡出發的列車</div>';
            return;
        }
        const now = sections.find(s => s.way === dir) || sections[0];     // 這個車種不走選定的方向時，暫時看第一個
        if (!dir) dir = now.way;
        const labels = sections.map(labelOf);
        dirsEl.replaceChildren(...sections.map((s, i) => button(
            // 終點相同的方向（並行的兩條線）加上第一站分辨
            labels.filter(l => l === labels[i]).length > 1 && labels[i] !== s.name ? `${labels[i]}（經 ${s.name}）` : `${labels[i]} 方面`,
            s === now, () => { dir = s.way; chosen = null; render(); })));
        const runs = {};
        rides.forEach(r => add(runs, r.type));
        const all = Object.keys(runs).sort((a, b) => runs[b] - runs[a]);
        typesEl.replaceChildren(...(all.length < 2 ? [] : [
            button('全部車種', !pick, () => { pick = null; rebuild(); }),
            ...all.map(t => button(t, pick === t, () => { pick = t; rebuild(); }, colorOf(t))),
        ]));
        const top = body.scrollTop, left = body.scrollLeft;
        body.innerHTML = draw(now, earliest(shown()));
        body.scrollTop = keepScroll ? top : 0;
        body.scrollLeft = keepScroll ? left : 0;
        const at = tips.findIndex(t => t.n.key === chosen);
        if (at >= 0) explain(at);
        else infoEl.textContent = '點車站可看搭哪一班車' + (hidden.length ? `（停站欄放不下：${hidden.join('、')}）` : '');
    }

    function explain(i) {
        const { n, b } = tips[i];
        chosen = n.key;
        body.querySelectorAll('.direct-map-row').forEach(g => g.classList.toggle('chosen', Number(g.dataset.i) === i));
        if (!b) {
            infoEl.textContent = total(n.s) ? `${n.name}：這個時刻以後沒有直達車` : `${n.name}：列車都通過不停`;
            return;
        }
        const { train, as, seq, looped } = b.ride;
        const label = [settings.show_train_type === false ? '' : b.ride.type,
            settings.show_train_id === false ? '' : noOf(as).split('|')[0]].filter(Boolean).join(' ') || '列車';
        const text = document.createElement('span');
        text.textContent = `${n.name}：搭 ${formatTimeDisplay(b.dep)} ${label}（${looped ? '繞行一圈' : `往 ${seq[seq.length - 1].name}`}），${formatTimeDisplay(b.arr)} 到，車程 ${b.arr - b.dep} 分`;
        infoEl.replaceChildren(text, button('在運行圖顯示', false, () => {
            close();
            window.triggerSelectTrain(train.no || train.train_no);
        }));
    }

    function setNow() {
        const m = Math.floor(getCurrentSystemMinutes());
        timeInput.value = `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
    }

    async function open(stationId) {
        if (!topology || !timetable.length) return;
        const mine = ++opened;
        const name = getStationName(stationId);
        root = { id: String(stationId), name, key: plainName(name), co: '' };
        pick = dir = chosen = null;
        $('direct-map-title').textContent = `${name} 直達圖`;
        $('direct-map-date').textContent = `${{ weekday: '平日', holiday: '土休日' }[currentDate] || currentDate} 時刻表，不含換車`;
        setNow();
        dirsEl.replaceChildren();
        typesEl.replaceChildren();
        infoEl.textContent = '';
        body.innerHTML = '<div class="stop-pattern-empty">整理時刻表中…</div>';
        modal.style.display = 'flex';

        const paths = new Set();
        timetable.forEach(t => (t.segments || []).forEach(seg => { if (seg.is_other && seg.system_path) paths.add(seg.system_path); }));
        const loaded = new Map(await Promise.all([...paths].map(async p => [p, await loadGraph(p)])));
        if (mine !== opened || !isOpen()) return;
        rides = collect(loaded);
        // 本站所屬公司：第一段就是他社時才需要標「以下 ○○」
        const seg = topology.segments.find(s => s.stations.some(st => String(st.id) === root.id));
        const member = seg && composeMembers.find(m => String(seg.id).startsWith(`${m.key}/`));
        root.co = stationArea(root.id) || (member ? member.name : settings.system_name || '');
        rebuild();
    }
    const close = () => { modal.style.display = 'none'; opened++; };

    body.addEventListener('click', (e) => {
        const row = e.target.closest('.direct-map-row');
        if (row) explain(Number(row.dataset.i));
    });
    timeInput.addEventListener('input', () => { if (tree) render(true); });
    $('direct-map-now').addEventListener('click', () => { setNow(); if (tree) render(true); });
    modal.querySelector('.info-modal-close').addEventListener('click', close);
    modal.addEventListener('click', (e) => { if (e.target === modal) close(); });
    window.addEventListener('resize', () => { if (isOpen() && tree) render(true); });
    window.addEventListener('keydown', (e) => {
        if (e.key !== 'Escape' || !isOpen()) return;
        close();
        e.stopImmediatePropagation();   // 不要連運行圖的選取一起清掉
    }, true);

    return { open };
})();

// ==========================================
// ◀▶ 上一頁／下一頁
//   一步＝看的東西變了：首頁或哪個系統、日期、路線、選取的列車或車站、路線過濾、車種、開著的視窗。
//   拖曳縮放不算一步，但會記住，回來時停在原本的位置。由 redrawAll 與視窗開關觸發 note()，比對後才記錄，
//   所以各功能不必自己呼叫。與瀏覽器的歷史同步（pushState），瀏覽器的上一頁、手機的返回手勢也是同一套。
// ==========================================
const ViewHistory = (() => {
    const landing = document.getElementById('landing-page');
    const modals = [...document.querySelectorAll('.info-modal')];
    const backBtns = document.querySelectorAll('.nav-back'), nextBtns = document.querySelectorAll('.nav-next');
    const MAX = 60;                        // 只留最近幾步；更早的回首頁
    const session = Date.now();            // 重新整理後，瀏覽器裡舊的步驟已經沒有內容可回復
    const entries = [];
    let pos = 0, wanted = 0, running = false, held = 0, timer = 0;

    const ids = new WeakMap();
    let serial = 0;
    const idOf = (x) => { if (!x) return ''; if (!ids.has(x)) ids.set(x, ++serial); return ids.get(x); };
    const isHome = () => landing.style.display !== 'none';
    const isOpen = (modal) => modal.style.display !== 'none';
    const given = () => (settings && settings.network_country ? settings : null);     // 全國選線、全國轉乘的臨時組合
    const drawnFor = new Map();            // 視窗 → 上次開著時的班表：沒換過就直接再顯示，不必重做內容

    function capture() {
        const modal = modals.find(isOpen), overlay = modal ? modal.id : '';
        if (modal) drawnFor.set(overlay, idOf(timetable));
        const extra = {
            overlay,
            transfer: overlay === 'transfer-modal' ? TransferUI.state() : null,
            country: overlay === 'network-map-modal' ? NetworkMap.country() : null,
            iso: overlay === 'network-map-modal' ? NetworkMap.isoState() : null,
        };
        const iso = extra.iso ? extra.iso.origin : null;       // 等時圈換起站算一步，改時間不算
        if (isHome()) return { home: true, ...extra, key: { home: true, overlay, iso } };
        const preset = currentRouteView === CUSTOM_VIEW_KEY ? settings.view_presets[CUSTOM_VIEW_KEY] : null;
        const train = selectedTrain ? selectedTrain.no || selectedTrain.train_no : null;
        return {
            ...extra, path: currentSystemPath, given: given(), date: currentDate, view: currentRouteView, preset, train,
            station: selectedStation, filter: activeRouteFilterTrains, shown: TransferUI.shownState(), types: [...activeTrainTypes],
            search: document.getElementById('search-input').value, camera: { ...camera },
            scale: { scaleX: CONFIG.scaleX, scaleY: CONFIG.scaleY, scaleX_fit: CONFIG.scaleX_fit, scaleY_fit: CONFIG.scaleY_fit },
            key: { home: false, overlay, iso, system: `${currentSystemPath}|${idOf(given())}`, date: currentDate, view: `${currentRouteView}|${idOf(preset)}`,
                   train, station: selectedStation, filter: idOf(activeRouteFilterTrains), types: [...activeTrainTypes].sort().join() },
        };
    }
    const changes = (a, b) => [...new Set([...Object.keys(a.key), ...Object.keys(b.key)])].filter(k => a.key[k] !== b.key[k]);

    function sync() {
        backBtns.forEach(b => { b.disabled = pos === 0; });
        nextBtns.forEach(b => { b.disabled = pos >= entries.length - 1; });
    }

    // 同一個動作裡的好幾次重畫只看最後的結果
    function note() {
        if (!timer) timer = setTimeout(() => { timer = 0; record(); }, 0);
    }

    function record() {
        if (running || held) return;
        const now = capture(), old = entries[pos], diff = changes(now, old);
        if (!diff.length) { entries[pos] = { ...now, only: old.only }; return; }      // 只是移動或縮放
        if (old.overlay === 'transfer-modal') old.transfer = TransferUI.state();       // 離開前的查詢條件
        // 關掉視窗、回到開啟前的畫面：等於上一頁
        if (diff.join() === 'overlay' && !now.overlay && pos > 0 && entries[pos - 1] && !changes(now, entries[pos - 1]).length) {
            entries[--pos] = { ...now, only: entries[pos].only };
            wanted = pos;
            history.back();
            return sync();
        }
        // 連續勾選車種、邊打字邊過濾：合併成一步
        const only = diff.length === 1 && ['types', 'filter'].includes(diff[0]) ? diff[0] : null;
        if (only && old.only === only && pos === entries.length - 1) { entries[pos] = { ...now, only }; return; }
        entries.length = pos + 1;
        entries.push({ ...now, only });
        wanted = ++pos;
        if (pos >= MAX) entries[pos - MAX] = null;
        history.pushState({ session, step: pos }, '');
        sync();
    }

    async function restore(e) {
        // 地圖選站取消後會回到轉乘查詢視窗，所以要關到全部關掉為止
        for (let i = 0, modal; i < modals.length && (modal = modals.find(isOpen)); i++) modal.querySelector('.info-modal-close').click();
        if (!e || e.home) {
            if (!isHome()) goHome();
        } else {
            if (currentSystemPath !== e.path || given() !== e.given || !timetable.length) await enterSystem(e.path, e.given, e.date);
            else {
                if (isHome()) {
                    landing.style.display = 'none';
                    document.getElementById('app').style.display = 'flex';
                    startClock();
                }
                if (currentDate !== e.date) {
                    await loadTimetableData(e.date, { redraw: false });
                    showDate();
                }
            }
            if (currentSystemPath !== e.path || !timetable.length) return;       // 載入失敗
            const swapped = e.preset && settings.view_presets[CUSTOM_VIEW_KEY] !== e.preset;
            if (swapped) {
                settings.view_presets[CUSTOM_VIEW_KEY] = e.preset;
                buildRouteSelector();
            }
            if (swapped || currentRouteView !== e.view) handleRouteSwitch(e.view, true);

            activeTrainTypes = new Set(e.types);
            document.querySelectorAll('#train-type-container .pill-btn').forEach(b => { if (b._updateStyle) b._updateStyle(); });
            (window._allGroupUpdateFns || []).forEach(fn => fn());
            activeRouteFilterTrains = e.filter;
            TransferUI.restoreShown(e.shown);

            selectedTrain = selectedStation = null;
            if (e.train) window.triggerSelectTrain(e.train, false, true);
            else if (e.station) updateBottomPanelStation(selectedStation = e.station);
            else updateBottomPanel(null);
            window.updateSearchInputText(e.search);

            Object.assign(CONFIG, e.scale);
            loopHeight = loopKm * CONFIG.scaleY;
            camera = { ...e.camera };
            redrawAll();
        }
        if (e && e.overlay) reopen(e);
    }

    function reopen(e) {
        const modal = document.getElementById(e.overlay);
        if (e.overlay === 'network-map-modal') NetworkMap.resume(e.country, e.iso);
        else if (e.overlay === 'transfer-modal') TransferUI.resume(e.transfer);
        else if (e.overlay === 'info-modal' || drawnFor.get(e.overlay) === idOf(timetable)) modal.style.display = 'flex';
        else if (e.overlay === 'stop-pattern-modal') StopPattern.open();
        else if (e.overlay === 'direct-map-modal' && e.station) DirectMap.open(e.station);
    }

    // 載入中又按了好幾次：做完手上這步，再直接到最後要去的那一步
    async function go(n) {
        wanted = n;
        if (running) return;
        running = true;
        while (pos !== wanted) {
            const n = wanted, { only } = entries[n] || {};
            try { await restore(entries[n]); } catch (e) { console.error('無法回復畫面', e); }
            pos = n;
            entries[n] = { ...capture(), only };       // 重新載入過的物件不同，換成現在的
            sync();
        }
        running = false;
    }

    window.addEventListener('popstate', ({ state }) => {
        const n = state && state.session === session ? state.step : 0;
        if (n === pos && !running) return;
        // 看起來一樣的一步（車種勾掉又勾回來）直接略過
        const dir = Math.sign(n - pos), next = n + dir;
        if (!running && entries[n] && entries[pos] && next >= 0 && next < entries.length && !changes(entries[n], entries[pos]).length) {
            wanted = pos = n;
            return history.go(dir);
        }
        go(n);
    });
    backBtns.forEach(b => b.addEventListener('click', () => history.back()));
    nextBtns.forEach(b => b.addEventListener('click', () => history.forward()));
    const watcher = new MutationObserver(note);
    [landing, ...modals].forEach(el => watcher.observe(el, { attributes: true, attributeFilter: ['style'] }));

    entries.push(capture());
    history.replaceState({ session, step: 0 }, '');
    sync();
    return { note, hold: () => { held++; }, release: () => { held--; note(); } };
})();
