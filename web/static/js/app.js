// ===== 全局变量 =====
let trendChart = null;
let searchTimer = null;
let currentPlant = null;      // 当前已选植物对象
let allCategories = [];       // 植物分类列表
let isEditingPlant = false;   // 是否正在编辑植物
let lastAdviceTime = 0;       // 上次加载AI建议的时间戳
const ADVICE_COOLDOWN = 60 * 1000; // AI建议冷却时间：60秒
let pumpDisplayState = 'need';    // 水泵显示状态: 'need'|'running'|'done'
let pumpRunningTimer = null;      // 浇水状态定时器
let adviceDisplayTimer = null;    // AI建议显示定时器：6秒后切换为loading
const ADVICE_DISPLAY_DURATION = 14000; // 建议显示时长：14秒（15秒周期中 loading 仅约1秒）

// ===== 传感器页面轮询 =====
let sensorPollTimer = null;
const SENSOR_POLL_INTERVAL = 5000; // 传感器数据轮询间隔：5秒
let sensorDataLoading = false;     // 防止并发请求

// ===== 浇水历史轮询 =====
let wateringPollTimer = null;
const WATERING_POLL_INTERVAL = 15000; // 浇水历史+AI建议轮询间隔：15秒（匹配后端LLM周期）

// ===== 视图路由 =====
let currentView = 'Dashboard';
let currentPotId = 1;  // 当前选中的花盆编号

function showView(name) {
    currentView = name;
    document.querySelectorAll('.view').forEach(v => v.classList.add('hidden'));
    document.getElementById('view' + name).classList.remove('hidden');
    document.querySelectorAll('.nav-item').forEach(n => {
        n.classList.toggle('active', n.dataset.view === name);
    });
    window.scrollTo({ top: 0, behavior: 'smooth' });

    // 传感器页面：进入时立即刷新并启动轮询，离开时停止轮询
    if (name === 'Sensors') {
        loadLatest();
        startSensorPoll();
    } else {
        stopSensorPoll();
    }
}

function startSensorPoll() {
    stopSensorPoll();
    sensorPollTimer = setInterval(() => {
        if (currentView === 'Sensors' && !sensorDataLoading) {
            loadLatest();
        }
    }, SENSOR_POLL_INTERVAL);
}

function stopSensorPoll() {
    if (sensorPollTimer) {
        clearInterval(sensorPollTimer);
        sensorPollTimer = null;
    }
}

function startWateringPoll() {
    stopWateringPoll();
    wateringPollTimer = setInterval(() => {
        loadAdvice();
        loadWateringLogs();
    }, WATERING_POLL_INTERVAL);
}

function stopWateringPoll() {
    if (wateringPollTimer) {
        clearInterval(wateringPollTimer);
        wateringPollTimer = null;
    }
}

// ===== 主题管理 =====
function initTheme() {
    const saved = localStorage.getItem('theme') || 'auto';
    applyTheme(saved);
}

function applyTheme(mode) {
    const html = document.documentElement;
    if (mode === 'auto') {
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        html.setAttribute('data-theme', prefersDark ? 'dark' : 'light');
    } else {
        html.setAttribute('data-theme', mode);
    }
    localStorage.setItem('theme', mode);
    updateChartTheme();
}

function toggleTheme() {
    const current = document.documentElement.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    applyTheme(next);
}

// ===== 运行模式 =====
// ===== 浇水模式 =====
let currentWateringMode = 'manual';
const wateringModeDescMap = {
    'auto': '系统将根据传感器数据自动判断是否需要浇水，无需人工干预',
    'manual': '系统只给出浇水建议，需要您手动点击浇水按钮执行'
};

// ===== 运行模式 =====
let currentRunMode = 'interval';
const runModeDescMap = {
    interval: '每小时自动采集一次，适合长期监测，低功耗',
    continuous: '每5秒实时采集上传，适合调试与短时精细观测'
};

function initModes() {
    loadWateringMode();
    loadRunMode();

    // 浇水模式按钮
    document.querySelectorAll('#modeToggle .mode-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const mode = btn.dataset.mode;
            if (mode === currentWateringMode) return;
            currentWateringMode = mode;
            updateWateringModeUI();
            setWateringMode(mode);
        });
    });

    // 运行模式按钮
    document.querySelectorAll('#runModeToggle .mode-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const mode = btn.dataset.runMode;
            if (mode === currentRunMode) return;
            currentRunMode = mode;
            updateRunModeUI();
            setRunMode(mode);
        });
    });
}

async function loadWateringMode() {
    try {
        const res = await fetch('/api/mode');
        const data = await res.json();
        if (data.code === 200) {
            currentWateringMode = data.mode;
            updateWateringModeUI();
        }
    } catch (e) {
        console.error('加载浇水模式失败', e);
    }
}

async function setWateringMode(mode) {
    try {
        await fetch('/api/mode', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({mode: mode})
        });
    } catch (e) {
        console.error('设置浇水模式失败', e);
    }
}

function updateWateringModeUI() {
    document.querySelectorAll('#modeToggle .mode-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === currentWateringMode);
    });
    const descEl = document.getElementById('modeDesc');
    if (descEl) descEl.textContent = wateringModeDescMap[currentWateringMode];

    const isManual = currentWateringMode === 'manual';

    // 手动模式下显示快速浇水按钮（模式卡片内）
    const inlinePump = document.getElementById('manualPumpInline');
    if (inlinePump) {
        inlinePump.style.display = isManual ? 'flex' : 'none';
    }

    // 水泵控制卡片：两种模式都显示，但按钮根据模式控制
    const pumpCard = document.getElementById('pumpCard');
    if (pumpCard) {
        pumpCard.style.display = 'block';
    }

    // 控制水泵卡片内的手动浇水按钮和下拉框
    const manualBtn = document.getElementById('manualPumpBtn');
    const manualDur = document.getElementById('manualPumpDuration');
    const pumpActions = document.querySelector('.pump-actions');
    if (manualBtn) manualBtn.style.display = isManual ? 'inline-flex' : 'none';
    if (manualDur) manualDur.style.display = isManual ? 'inline-block' : 'none';
    if (pumpActions) pumpActions.style.display = isManual ? 'flex' : 'none';
}

async function loadRunMode() {
    try {
        const res = await fetch('/api/run-mode');
        const data = await res.json();
        if (data.code === 200) {
            currentRunMode = data.run_mode;
            updateRunModeUI();
        }
    } catch (e) {
        console.error('加载运行模式失败', e);
    }
}

async function setRunMode(mode) {
    try {
        const res = await fetch('/api/run-mode', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({run_mode: mode})
        });
        const data = await res.json();
        if (data.code === 200) {
            // 切换模式后，如果是 Sensors 页面则立即刷新图表
            if (currentView === 'Sensors') {
                loadLatest();
            }
        }
    } catch (e) {
        console.error('设置运行模式失败', e);
    }
}

function updateRunModeUI() {
    document.querySelectorAll('#runModeToggle .mode-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.runMode === currentRunMode);
    });
    const descEl = document.getElementById('runModeDesc');
    if (descEl) descEl.textContent = runModeDescMap[currentRunMode];
}

// ===== 初始化 =====
document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initChart();
    initModes();
    bindEvents();
    loadCategories();
    loadAll();
    startWateringPoll();
});

window.addEventListener('beforeunload', () => {
    stopWateringPoll();
});

function bindEvents() {
    document.getElementById('refreshBtn').addEventListener('click', resetAndLoadAll);
    document.getElementById('mockDryBtn').addEventListener('click', generateMockDry);
    document.getElementById('mockWetBtn').addEventListener('click', generateMockWet);
    document.getElementById('manualPumpBtn').addEventListener('click', manualPump);
    // 手动刷新 AI 建议按钮
    const refreshAdviceBtn = document.getElementById('refreshAdviceBtn');
    if (refreshAdviceBtn) {
        refreshAdviceBtn.addEventListener('click', async () => {
            refreshAdviceBtn.disabled = true;
            try {
                await loadAdvice(true);
            } finally {
                refreshAdviceBtn.disabled = false;
            }
        });
    }
    // 模式卡片内的手动浇水按钮
    const inlineBtn = document.getElementById('manualPumpInlineBtn');
    if (inlineBtn) {
        inlineBtn.addEventListener('click', () => {
            // 同步时长选择到主控制器
            const inlineDur = document.getElementById('manualPumpInlineDuration');
            const mainDur = document.getElementById('manualPumpDuration');
            if (inlineDur && mainDur) mainDur.value = inlineDur.value;
            manualPump();
        });
    }

    // 底部导航
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', () => showView(item.dataset.view));
    });

    // 返回按钮
    document.getElementById('backFromConfig').addEventListener('click', () => showView('Dashboard'));
    document.getElementById('backFromSensors').addEventListener('click', () => showView('Dashboard'));

    // 首页跳转到植物配置
    const gotoPlantBtn = document.getElementById('gotoPlantConfig');
    if (gotoPlantBtn) gotoPlantBtn.addEventListener('click', () => showView('Config'));
    const gotoPlantEmpty = document.getElementById('gotoPlantConfigEmpty');
    if (gotoPlantEmpty) gotoPlantEmpty.addEventListener('click', () => showView('Config'));

    // 高级功能按钮（预留）
    const potSelector = document.getElementById('potSelector');
    if (potSelector) {
        potSelector.addEventListener('change', (e) => switchPot(parseInt(e.target.value, 10)));
    }
    const loadAllPotsBtn = document.getElementById('loadAllPotsBtn');
    if (loadAllPotsBtn) loadAllPotsBtn.addEventListener('click', loadAllPots);
    const loadImagesBtn = document.getElementById('loadImagesBtn');
    if (loadImagesBtn) loadImagesBtn.addEventListener('click', loadImages);
    const loadDevicesBtn = document.getElementById('loadDevicesBtn');
    if (loadDevicesBtn) loadDevicesBtn.addEventListener('click', loadDevices);

    // Sensors 页面多盆/相册刷新
    const refreshPotsBtn = document.getElementById('refreshPotsBtn');
    if (refreshPotsBtn) refreshPotsBtn.addEventListener('click', loadAllPots);
    const refreshGalleryBtn = document.getElementById('refreshGalleryBtn');
    if (refreshGalleryBtn) refreshGalleryBtn.addEventListener('click', loadImages);

    // 植物搜索框
    const plantInput = document.getElementById('plantInput');
    plantInput.addEventListener('input', onPlantInput);
    plantInput.addEventListener('focus', onPlantInput);
    plantInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            const first = document.querySelector('.search-dropdown-item');
            if (first) first.click();
        }
        if (e.key === 'Escape') hideDropdown();
    });

    // 清空搜索
    document.getElementById('clearSearch').addEventListener('click', () => {
        plantInput.value = '';
        document.getElementById('clearSearch').style.display = 'none';
        searchPlants('');
        plantInput.focus();
    });

    // 点击外部关闭下拉
    document.addEventListener('click', (e) => {
        const wrap = document.getElementById('plantSearchWrap');
        if (!wrap.contains(e.target) && !dropdown.contains(e.target)) hideDropdown();
    });

    // 更换植物
    document.getElementById('changePlantBtn').addEventListener('click', enterEditMode);

    // 快捷标签
    document.querySelectorAll('#quickTags .chip').forEach(tag => {
        tag.addEventListener('click', () => selectPlantByName(tag.dataset.plant));
    });

    // 主题切换
    document.getElementById('themeToggle').addEventListener('click', toggleTheme);

    // 趋势图刷新按钮
    const refreshChartBtn = document.getElementById('refreshChartBtn');
    if (refreshChartBtn) {
        refreshChartBtn.addEventListener('click', () => {
            refreshChartBtn.disabled = true;
            loadLatest().finally(() => {
                setTimeout(() => { refreshChartBtn.disabled = false; }, 1000);
            });
        });
    }

    // 清空浇水历史按钮
    const clearWateringBtn = document.getElementById('clearWateringLogsBtn');
    if (clearWateringBtn) {
        clearWateringBtn.addEventListener('click', clearWateringLogs);
    }

    // LLM API 配置事件
    document.getElementById('saveLlmBtn').addEventListener('click', saveLLMConfig);
    document.getElementById('llmProvider').addEventListener('change', onProviderChange);
    document.getElementById('toggleApiKey').addEventListener('click', () => {
        const input = document.getElementById('llmApiKey');
        const use = document.querySelector('#toggleApiKey use');
        if (input.type === 'password') {
            input.type = 'text';
            use.setAttribute('href', '#icon-eye-off');
        } else {
            input.type = 'password';
            use.setAttribute('href', '#icon-eye');
        }
    });
}

// ===== 加载植物分类 =====
async function loadCategories() {
    try {
        const res = await fetch('/api/plants');
        const data = await res.json();
        if (data.code !== 200) return;
        allCategories = data.categories || [];
        renderCategoryTags();
    } catch (e) {
        console.error('加载分类失败', e);
    }
}

function renderCategoryTags() {
    const container = document.getElementById('categoryTags');
    container.innerHTML = '<button class="chip active" data-cat="">全部</button>';
    allCategories.forEach(cat => {
        const btn = document.createElement('button');
        btn.className = 'chip';
        btn.dataset.cat = cat;
        btn.textContent = cat;
        btn.addEventListener('click', () => {
            container.querySelectorAll('.chip').forEach(t => t.classList.remove('active'));
            btn.classList.add('active');
            searchPlants(document.getElementById('plantInput').value.trim(), cat);
        });
        container.appendChild(btn);
    });
}

// ===== 植物搜索 =====
function onPlantInput() {
    const val = document.getElementById('plantInput').value.trim();
    document.getElementById('clearSearch').style.display = val ? 'flex' : 'none';

    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
        const activeCat = document.querySelector('.chip.active');
        const cat = activeCat ? activeCat.dataset.cat : '';
        searchPlants(val, cat);
    }, 200);
}

async function searchPlants(q, category) {
    try {
        const url = new URL('/api/plants', window.location.origin);
        if (q) url.searchParams.set('q', q);
        if (category) url.searchParams.set('category', category);

        const res = await fetch(url);
        const data = await res.json();
        if (data.code !== 200) return;

        renderSearchDropdown(data.plants || []);
    } catch (e) {
        console.error('搜索失败', e);
    }
}

function renderSearchDropdown(plants) {
    const dropdown = document.getElementById('searchDropdown');
    if (!plants.length) {
        dropdown.innerHTML = '<div class="search-dropdown-empty">未找到相关植物，请尝试其他关键词</div>';
        showDropdownFixed(dropdown);
        return;
    }

    dropdown.innerHTML = plants.map(p => `
        <div class="search-dropdown-item" data-name="${p.name}">
            <div class="dropdown-avatar">${plantEmoji(p.name)}</div>
            <div class="dropdown-info">
                <div class="dropdown-name">${highlightMatch(p.name, document.getElementById('plantInput').value.trim())}</div>
                <div class="dropdown-meta">${p.desc}</div>
            </div>
            <div class="dropdown-tags">
                <span class="dropdown-tag cat">${p.category}</span>
                <span class="dropdown-tag diff">${p.difficulty}</span>
            </div>
        </div>
    `).join('');

    dropdown.querySelectorAll('.search-dropdown-item').forEach(item => {
        item.addEventListener('click', () => selectPlantByName(item.dataset.name));
    });

    showDropdownFixed(dropdown);
}

function showDropdownFixed(dropdown) {
    const wrap = document.getElementById('plantSearchWrap');
    if (!wrap) { dropdown.style.display = 'block'; return; }
    const rect = wrap.getBoundingClientRect();
    dropdown.classList.add('dropdown-fixed');
    dropdown.style.top = (rect.bottom + window.scrollY + 4) + 'px';
    dropdown.style.left = (rect.left + window.scrollX) + 'px';
    dropdown.style.width = rect.width + 'px';
    dropdown.style.display = 'block';
    document.body.appendChild(dropdown);
}


function hideDropdown() {
    const dropdown = document.getElementById('searchDropdown');
    dropdown.style.display = 'none';
    dropdown.classList.remove('dropdown-fixed');
    dropdown.style.top = '';
    dropdown.style.left = '';
    dropdown.style.width = '';
    const wrap = document.getElementById('plantSearchWrap');
    if (wrap && dropdown.parentElement !== wrap) {
        wrap.appendChild(dropdown);
    }
}

function highlightMatch(text, query) {
    if (!query) return text;
    const idx = text.indexOf(query);
    if (idx === -1) return text;
    return text.slice(0, idx) + '<b style="color:var(--primary)">' + text.slice(idx, idx + query.length) + '</b>' + text.slice(idx + query.length);
}

// ===== 植物选择 =====
async function selectPlantByName(name) {
    hideDropdown();
    document.getElementById('plantInput').value = name;
    document.getElementById('clearSearch').style.display = 'flex';

    try {
        // 保存到后端
        await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ plant_type: name })
        });

        // 获取植物详情
        const res = await fetch(`/api/plants/${encodeURIComponent(name)}`);
        const data = await res.json();
        if (data.code === 200 && data.plant) {
            currentPlant = data.plant;
            showPlantInfo(data.plant);
            updateDashPlant(data.plant);  // 同步更新首页植物信息
        } else {
            // 回退显示
            currentPlant = { name: name, category: '', water_needs: '', difficulty: '', desc: '' };
            showPlantInfo(currentPlant);
            updateDashPlant(currentPlant);  // 同步更新首页植物信息
        }

        // 刷新建议（切换植物强制刷新）
        await loadAdvice(true);
    } catch (e) {
        console.error('选择植物失败', e);
    }
}

function updateDashPlant(plant) {
    const main = document.getElementById('plantSummaryMain');
    const empty = document.getElementById('plantSummaryEmpty');
    if (!main || !empty) return;
    if (plant && plant.name) {
        main.style.display = 'flex';
        empty.style.display = 'none';
        document.getElementById('dashPlantAvatar').textContent = plantEmoji(plant.name);
        document.getElementById('dashPlantName').textContent = plant.name;
        const tags = [];
        if (plant.category) tags.push(`<span class="tag">${plant.category}</span>`);
        if (plant.water_needs) tags.push(`<span class="tag">需水${plant.water_needs}</span>`);
        document.getElementById('dashPlantTags').innerHTML = tags.join('');
    } else {
        main.style.display = 'none';
        empty.style.display = 'flex';
    }
}

function showPlantInfo(plant) {
    document.getElementById('plantSearchWrap').style.display = 'none';
    document.getElementById('quickSection').style.display = 'none';

    const card = document.getElementById('plantInfoCard');
    document.getElementById('plantAvatar').textContent = plantEmoji(plant.name);
    document.getElementById('plantInfoName').textContent = plant.name;
    document.getElementById('plantInfoCategory').textContent = plant.category || '未知分类';
    document.getElementById('plantInfoWater').textContent = (plant.water_needs ? '需水' + plant.water_needs : '');
    document.getElementById('plantInfoDiff').textContent = (plant.difficulty ? '难度' + plant.difficulty : '');
    document.getElementById('plantInfoDesc').textContent = plant.desc || '';
    card.style.display = 'block';
    isEditingPlant = false;
}

function enterEditMode() {
    document.getElementById('plantInfoCard').style.display = 'none';
    document.getElementById('plantSearchWrap').style.display = 'block';
    document.getElementById('quickSection').style.display = 'block';
    document.getElementById('plantInput').value = '';
    document.getElementById('clearSearch').style.display = 'none';
    document.getElementById('plantInput').focus();
    isEditingPlant = true;
    // 加载全部植物到下拉
    searchPlants('', '');
}

function plantEmoji(name) {
    const map = {
        '绿萝': '🌿', '吊兰': '🌱', '发财树': '🌳', '龟背竹': '🍃',
        '琴叶榕': '🌲', '橡皮树': '🌴', '幸福树': '🌳', '文竹': '🎋',
        '铜钱草': '🪙', '薄荷': '🌿', '迷迭香': '🌿', '罗勒': '🌿',
        '多肉': '🌵', '芦荟': '🪴', '仙人掌': '🌵', '虎皮兰': '🌿',
        '月季': '🌹', '茉莉花': '🌼', '栀子花': '🌸', '君子兰': '🪷',
        '兰花': '🪷', '蝴蝶兰': '🦋', '天堂鸟': '🦜',
        '万年青': '🌿', '竹芋': '🍀', '铁线蕨': '🌿',
        '蟹爪兰': '🌵', '长寿花': '🌺', '白掌': '🌿', '红掌': '🌺',
        '散尾葵': '🌴',
        '巴西木': '🌳',
        '滴水观音': '🍃',
        '春羽': '🌿',
        '孔雀竹芋': '🦚',
        '青苹果竹芋': '🍏',
        '镜面草': '🪞',
        '豆瓣绿': '🟢',
        '白玉虎皮兰': '🌿',
        '量天尺': '📏',
        '龙骨': '🦴',
        '金钻': '💎',
        '大叶绿萝': '🌿',
        '白金葛': '🌿',
        '银皇后': '👑',
        '彩叶芋': '🎨',
        '鸟巢蕨': '🪹',
        '狼尾蕨': '🐺',
        '波士顿蕨': '🌿',
        '苏铁': '🌴',
        '棕竹': '🎋',
        '袖珍椰子': '🥥',
        '富贵竹': '🎋',
        '罗汉松': '🌲',
        '薰衣草': '💜',
        '百里香': '🌿',
        '柠檬香蜂草': '🍋',
        '猫薄荷': '🐱',
        '紫苏': '🍃',
        '牛至': '🌿',
        '香茅': '🌾',
        '天竺葵': '🌸',
        '玉露': '💧',
        '生石花': '🪨',
        '熊童子': '🐻',
        '桃蛋': '🍑',
        '法师': '🧙',
        '钱串': '💰',
        '佛珠': '📿',
        '胧月': '🌙',
        '黑法师': '🧙‍♂️',
        '吉娃娃': '🐕',
        '牡丹': '🌺',
        '芍药': '🌸',
        '菊花': '🌼',
        '康乃馨': '🌷',
        '百合': '🌺',
        '郁金香': '🌷',
        '水仙': '🌼',
        '风信子': '🪻',
        '三角梅': '🌺',
        '杜鹃花': '🌸',
        '茶花': '🌺',
        '桂花': '🌼',
        '米兰': '🌸',
        '含笑': '😊',
        '紫薇': '💜',
        '绣球花': '🔵',
        '铁线莲': '🌸',
        '蔷薇': '🌹',
        '胡萝卜': '🥕',
        '土豆': '🥔',
        '洋葱': '🧅',
        '大蒜': '🧄',
        '生姜': '🫚',
        '南瓜': '🎃',
        '冬瓜': '🍈',
        '丝瓜': '🥒',
        '苦瓜': '😖',
        '芹菜': '🥬',
        '西兰花': '🥦',
        '花菜': '🥦',
        '甘蓝': '🥬',
        '莴笋': '🥬',
        '芦笋': '🌱',
        '豌豆': '🫛',
        '玉米': '🌽',
        '红薯': '🍠',
        '芋头': '🍠',
        '莲藕': '🪷',
        // 蔬菜
        '番茄': '🍅', '辣椒': '🌶️', '小白菜': '🥬', '生菜': '🥬',
        '菠菜': '🥬', '香菜': '🌿', '韭菜': '🌿', '小葱': '🌿',
        '黄瓜': '🥒', '茄子': '🍆', '草莓': '🍓', '豆角': '🫛',
        '空心菜': '🌿', '油麦菜': '🥬', '茼蒿': '🌿', '芥菜': '🥬',
        '樱桃萝卜': '🥕', '西葫芦': '🥒', '秋葵': '🌿', '蒜苗': '🧄'
    };
    return map[name] || '🌿';
}

// ===== 加载全部数据 =====
async function loadAll() {
    await Promise.all([
        loadLatest(),
        loadStatus(),
        loadAdvice(),
        loadForecast(),
        loadLLMConfig(),
        loadWateringLogs(),
        loadRunMode()
    ]);
}

// ===== 数字滚动动画 =====
function animateNumber(element, target, decimals = 1, suffix = '') {
    if (!element) return;
    const start = parseFloat(element.textContent) || 0;
    if (isNaN(start) && element.textContent.includes('--')) {
        element.textContent = target.toFixed(decimals) + suffix;
        element.classList.remove('number-flip');
        void element.offsetWidth; // reflow
        element.classList.add('number-flip');
        return;
    }
    const duration = 800;
    const startTime = performance.now();

    function step(now) {
        const elapsed = now - startTime;
        const progress = Math.min(elapsed / duration, 1);
        // ease-out-expo
        const ease = progress === 1 ? 1 : 1 - Math.pow(2, -10 * progress);
        const current = start + (target - start) * ease;
        element.textContent = current.toFixed(decimals) + suffix;
        if (progress < 1) requestAnimationFrame(step);
    }
    element.classList.remove('number-flip');
    void element.offsetWidth;
    element.classList.add('number-flip');
    requestAnimationFrame(step);
}

// ===== 传感器状态提示管理 =====
function showSensorStatus(type, message) {
    const metricsCard = document.querySelector('.metrics-card');
    if (!metricsCard) return;

    let statusEl = document.getElementById('sensorStatusBanner');
    if (!statusEl) {
        statusEl = document.createElement('div');
        statusEl.id = 'sensorStatusBanner';
        statusEl.style.cssText = 'padding:12px 16px;margin:12px 16px 0;border-radius:12px;font-size:14px;line-height:1.5;';
        metricsCard.insertBefore(statusEl, metricsCard.children[1] || null);
    }

    if (type === 'loading') {
        statusEl.style.cssText += 'background:var(--bg-elevated);color:var(--text-secondary);';
        statusEl.innerHTML = `⏳ ${message}`;
    } else if (type === 'error') {
        statusEl.style.cssText += 'background:rgba(244,63,94,0.08);color:var(--rose);';
        statusEl.innerHTML = `❌ ${message} <button class="text-btn" onclick="loadLatest()" style="margin-left:8px;font-weight:600;">重试</button>`;
    } else if (type === 'empty') {
        statusEl.style.cssText += 'background:var(--bg-elevated);color:var(--text-secondary);';
        statusEl.innerHTML = `📡 ${message}`;
    } else if (type === 'none') {
        if (statusEl) statusEl.remove();
    }
}

// ===== 获取最新传感器数据 =====
async function loadLatest() {
    if (sensorDataLoading) return;
    sensorDataLoading = true;

    const updateTimeEl = document.getElementById('updateTime');
    const prevText = updateTimeEl ? updateTimeEl.textContent : '';
    if (updateTimeEl) updateTimeEl.textContent = '⏳ 更新中...';

    // 在传感器页面显示 loading 提示
    if (currentView === 'Sensors') {
        showSensorStatus('loading', '正在获取传感器数据...');
    }

    try {
        const res = await fetch(`/api/latest?pot_id=${currentPotId}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);

        const data = await res.json();
        if (data.code !== 200) throw new Error(data.msg || '服务器响应异常');

        const latest = data.latest;
        const history = data.history || [];

        // 植物信息处理
        if (data.plant) {
            currentPlant = data.plant;
            showPlantInfo(data.plant);
            updateDashPlant(data.plant);
        } else if (data.plant_type) {
            currentPlant = { name: data.plant_type, category: '', water_needs: '', difficulty: '', desc: '' };
            showPlantInfo(currentPlant);
            updateDashPlant(currentPlant);
        } else {
            // 无植物，进入编辑模式
            enterEditMode();
            updateDashPlant(null);
        }

        // 同步后端的运行模式到前端（解决前后端不一致问题）
        if (data.run_mode) {
            currentRunMode = data.run_mode;
            updateRunModeUI();
        }

        // 根据运行模式动态更新图表标题
        const chartTitleEl = document.getElementById('trendChartTitle');
        if (chartTitleEl) {
            chartTitleEl.textContent = currentRunMode === 'interval' ? '24小时趋势' : '5分钟趋势';
        }

        if (latest) {
            showSensorStatus('none'); // 清除状态提示

            animateNumber(document.getElementById('soilMoisture'), latest.soil_moisture, 1);
            animateNumber(document.getElementById('temperature'), latest.temperature, 1);
            animateNumber(document.getElementById('humidity'), latest.humidity, 1);
            animateNumber(document.getElementById('light'), latest.light, 0);
            document.getElementById('dryRate').textContent = `干燥速率：${latest.dry_rate.toFixed(1)} %/天`;
            document.getElementById('updateTime').textContent = '更新时间：' + formatTime(latest.timestamp);

            // 更新进度条
            const soilProg = Math.max(0, Math.min(100, latest.soil_moisture));
            const tempProg = Math.max(0, Math.min(100, (latest.temperature / 50) * 100));
            const humidProg = Math.max(0, Math.min(100, latest.humidity));
            const lightProg = Math.max(0, Math.min(100, (latest.light / 1000) * 100));
            document.getElementById('soilProgress').style.width = soilProg + '%';
            document.getElementById('tempProgress').style.width = tempProg + '%';
            document.getElementById('humidProgress').style.width = humidProg + '%';
            document.getElementById('lightProgress').style.width = lightProg + '%';

            updateFusionMetrics(latest);
        } else {
            // 无传感器数据：显示引导提示
            document.getElementById('updateTime').textContent = '更新时间：--';
            document.getElementById('dryRate').textContent = '干燥速率：-- %/天';
            showSensorStatus('empty', '暂无传感器数据，请确认 ESP32 已通电并上传数据。首次使用可点击下方的「模拟干燥」或「模拟湿润」按钮测试界面。');
        }

        updateChart(history);
    } catch (e) {
        console.error('传感器数据加载失败', e);
        if (updateTimeEl) updateTimeEl.textContent = '❌ 更新失败';
        showSensorStatus('error', e.message || '网络连接失败，请检查设备状态');
    } finally {
        sensorDataLoading = false;
    }
}

// ===== 更新融合指标展示 =====
function updateFusionMetrics(latest) {
    const pwdiEl = document.getElementById('pwdi');
    const pwdiRing = document.getElementById('pwdiRing');
    const et0El = document.getElementById('et0');
    const vpdEl = document.getElementById('vpd');
    const urgencyEl = document.getElementById('urgency');

    if (latest.pwdi !== undefined && latest.pwdi !== null) {
        const val = Math.max(0, Math.min(100, latest.pwdi));
        animateNumber(pwdiEl, val, 0);
        // SVG ring: circumference = 2 * PI * 60 ≈ 377
        const circumference = 377;
        const offset = circumference * (1 - val / 100);
        pwdiRing.style.strokeDashoffset = offset;

        // 根据 PWDI 数值动态改变环颜色
        let ringColor;
        if (val >= 70) {
            ringColor = '#34D399'; // 绿色 - 良好
            pwdiRing.setAttribute('stroke', '#34D399');
        } else if (val >= 40) {
            ringColor = '#F59E0B'; // 琥珀 - 注意
            pwdiRing.setAttribute('stroke', '#F59E0B');
        } else {
            ringColor = '#F43F5E'; // 红色 - 紧急
            pwdiRing.setAttribute('stroke', '#F43F5E');
        }
        // 同时更新 PWDI 文字颜色
        pwdiEl.style.background = `linear-gradient(135deg, var(--text-primary), ${ringColor})`;
        pwdiEl.style.webkitBackgroundClip = 'text';
        pwdiEl.style.webkitTextFillColor = 'transparent';
        pwdiEl.style.backgroundClip = 'text';
    } else {
        pwdiEl.textContent = '--';
        pwdiRing.style.strokeDashoffset = 377;
        pwdiRing.setAttribute('stroke', 'url(#pwdiGradient)');
    }

    et0El.textContent = latest.et0_mm_day !== undefined ? latest.et0_mm_day.toFixed(2) : '--';
    vpdEl.textContent = latest.vpd_kpa !== undefined ? latest.vpd_kpa.toFixed(2) : '--';

    if (latest.urgency_level) {
        const levelMap = {
            'urgent': { text: '急需浇水', cls: 'red', color: '#F43F5E' },
            'moderate': { text: '建议浇水', cls: 'amber', color: '#F59E0B' },
            'watch': { text: '注意观察', cls: 'yellow', color: '#FBBF24' },
            'good': { text: '状态良好', cls: 'green', color: '#34D399' }
        };
        const info = levelMap[latest.urgency_level] || levelMap['watch'];
        urgencyEl.innerHTML = `<span class="status-badge ${info.cls}">${info.text}</span>`;
    } else {
        urgencyEl.textContent = '--';
    }
}

// ===== 获取设备状态 =====
async function loadStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        if (data.code !== 200) return;

        const statusEl = document.getElementById('deviceStatus');
        if (data.online) {
            statusEl.innerHTML = '<span class="status-dot online"></span><span class="status-text">在线</span>';
        } else {
            statusEl.innerHTML = '<span class="status-dot offline"></span><span class="status-text">离线</span>';
        }

        // 更新浇水模式显示
        if (data.watering_mode) {
            currentWateringMode = data.watering_mode;
            document.querySelectorAll('#modeToggle .mode-btn').forEach(btn => {
                btn.classList.toggle('active', btn.dataset.mode === data.watering_mode);
            });
            const descEl = document.getElementById('modeDesc');
            if (descEl && wateringModeDescMap[data.watering_mode]) {
                descEl.textContent = wateringModeDescMap[data.watering_mode];
            }
            updateWateringModeUI();
        }

        const ledEl = document.getElementById('ledStatus');
        const ledMap = {
            'green': { text: '状态良好', cls: 'green' },
            'yellow': { text: '建议浇水', cls: 'amber' },
            'blue': { text: '正在浇水', cls: 'blue' },
            'red': { text: '紧急缺水', cls: 'red' }
        };
        const ledInfo = ledMap[data.led_status] || { text: data.led_status || '--', cls: '' };
        ledEl.textContent = ledInfo.text;
        ledEl.className = 'status-badge ' + ledInfo.cls;

        document.getElementById('lastSeen').textContent = data.last_seen ? formatTime(data.last_seen) : '--';

        // 新硬件状态显示（预留）
        const lightEl = document.getElementById('lightStatus');
        if (lightEl) lightEl.textContent = data.light_on ? '开启' : '关闭';
        const shadeEl = document.getElementById('shadeStatus');
        if (shadeEl) shadeEl.textContent = (data.shade_angle !== undefined ? data.shade_angle : '--') + '°';

        // 控制指令展示
        const pumpCard = document.getElementById('pumpCard');
        const waterCmd = document.getElementById('waterCommand');
        const pumpDur = document.getElementById('pumpDuration');
        const pumpTrigger = document.getElementById('pumpTrigger');
        pumpCard.style.display = 'block';
        // 根据运行模式和触发方式显示不同状态
        const isInterval = data.run_mode === 'interval';
        const isManual = data.pump_trigger === 'manual';
        if (data.water_command) {
            if (isInterval && isManual) {
                waterCmd.innerHTML = '<span class="status-badge amber">已保存，下次唤醒执行</span>';
            } else if (isManual) {
                waterCmd.innerHTML = '<span class="status-badge blue">手动命令已下发</span>';
            } else {
                waterCmd.innerHTML = '<span class="status-badge blue">正在浇水</span>';
            }
        } else if (data.led_status === 'yellow') {
            waterCmd.innerHTML = '<span class="status-badge red">需要浇水</span>';
        } else {
            waterCmd.innerHTML = '<span class="status-badge green">无需浇水</span>';
        }
        pumpDur.textContent = data.pump_duration > 0 ? (data.pump_duration + ' 秒') : '--';
        pumpTrigger.textContent = isManual ? '手动' : (data.pump_trigger === 'auto' ? '自动' : '--');
    } catch (e) {
        console.error('加载状态失败', e);
    }
}

// ===== 获取 AI 建议 =====
async function loadAdvice(force = false) {
    const container = document.getElementById('adviceContent');

    // 冷却检查：非强制模式下不重复请求
    // auto 模式下冷却 10 秒（匹配 ESP32 上传间隔），其他模式 60 秒
    const now = Date.now();
    const cooldown = currentWateringMode === 'auto' ? 15000 : ADVICE_COOLDOWN;
    if (!force && now - lastAdviceTime < cooldown) {
        return;
    }
    lastAdviceTime = now;

    // 清除旧的显示定时器
    if (adviceDisplayTimer) {
        clearTimeout(adviceDisplayTimer);
        adviceDisplayTimer = null;
    }

    container.innerHTML = '<div class="loading">正在分析环境数据…</div>';

    try {
        // force=true 时调用刷新接口，强制重新生成建议
        const endpoint = force ? '/api/advice/refresh' : '/api/advice';
        const res = await fetch(endpoint, force ? { method: 'POST' } : {});
        const data = await res.json();
        if (data.code !== 200 || !data.advice) {
            container.innerHTML = '<div class="loading" style="color:var(--rose)">获取建议失败</div>';
            return;
        }

        const advice = data.advice;
        const plant = advice.plant || currentPlant?.name || '植物';
        const isMock = data.mock_mode || advice.source === 'mock';
        const mockBadge = isMock ? '<span class="status-badge amber" style="margin-left:8px;font-size:12px;">模拟</span>' : '';

        let html = '';
        if (advice.water) {
            html = `
                <div class="advice-simple" id="adviceResult">
                    <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
                        <span class="status-badge red">建议浇水</span>
                        ${mockBadge}
                    </div>
                    <p style="font-size:15px;color:var(--text-primary);line-height:1.7;margin-bottom:12px;">
                        ${advice.text || `${plant} 当前需要浇水。`}
                    </p>
                    <div style="display:flex;gap:16px;flex-wrap:wrap;">
                        <div><span style="color:var(--text-tertiary);font-size:12px;">建议水量</span><div style="font-size:16px;font-weight:600;color:var(--text-primary);">${advice.amount || '--'}</div></div>
                        <div><span style="color:var(--text-tertiary);font-size:12px;">最佳时间</span><div style="font-size:16px;font-weight:600;color:var(--text-primary);">${advice.best_time || '--'}</div></div>
                    </div>
                </div>
            `;
        } else {
            html = `
                <div class="advice-simple" id="adviceResult">
                    <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
                        <span class="status-badge green">无需浇水</span>
                        ${mockBadge}
                    </div>
                    <p style="font-size:15px;color:var(--text-primary);line-height:1.7;">
                        ${advice.text || `${plant} 当前状态良好，无需浇水。`}
                    </p>
                </div>
            `;
        }

        // 如果有大模型错误，显示提示
        if (data.llm_error) {
            html += `<div style="margin-top:10px;padding:8px 12px;background:var(--bg-elevated);border-radius:8px;font-size:12px;color:var(--text-tertiary);">💡 ${data.llm_error}</div>`;
        }

        container.innerHTML = html;

        // 6 秒后切换为 loading 界面，提示正在分析中
        adviceDisplayTimer = setTimeout(() => {
            const resultEl = document.getElementById('adviceResult');
            if (resultEl) {
                resultEl.innerHTML = `
                    <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
                        <span class="status-badge blue">AI 分析中</span>
                    </div>
                    <p style="font-size:15px;color:var(--text-secondary);line-height:1.7;">
                        正在融合多源传感器数据，生成养护建议…
                    </p>
                `;
            }
        }, ADVICE_DISPLAY_DURATION);
    } catch (e) {
        console.error('加载AI建议失败', e);
        container.innerHTML = '<div class="loading" style="color:var(--rose)">网络错误，请稍后重试</div>';
    }
}

// ===== 清空浇水历史 =====
async function clearWateringLogs() {
    if (!confirm('确定要清空所有浇水历史记录吗？这将重置自动浇水的冷却保护期。')) {
        return;
    }
    try {
        const res = await fetch('/api/watering-logs', { method: 'DELETE' });
        const data = await res.json();
        if (data.code === 200) {
            showToast('浇水历史已清空');
            loadWateringLogs();
        } else {
            showToast('清空失败', 'error');
        }
    } catch (e) {
        console.error('清空浇水历史失败', e);
        showToast('网络错误', 'error');
    }
}

// ===== 获取浇水历史 =====
async function loadWateringLogs() {
    const card = document.getElementById('wateringCard');
    const container = document.getElementById('wateringContent');
    const statsEl = document.getElementById('wateringStats');

    // 卡片常态化显示
    card.style.display = 'block';

    try {
        const res = await fetch('/api/watering-logs?limit=20');
        const data = await res.json();
        if (data.code !== 200) {
            container.innerHTML = '<div class="loading">暂无浇水记录</div>';
            statsEl.textContent = '';
            return;
        }

        const logs = data.logs || [];
        const stats = data.stats || {};

        if (logs.length === 0) {
            container.innerHTML = '<div class="loading">暂无浇水记录</div>';
            statsEl.textContent = `今日 0/${stats.daily_max || 10} 次`;
            return;
        }

        // 顶部统计
        let statText = `今日 ${stats.today_count || 0}/${stats.daily_max || 10} 次`;
        if (stats.cooldown_remaining_sec > 0) {
            if (stats.cooldown_remaining_sec < 60) {
                statText += ` · 冷却 ${stats.cooldown_remaining_sec} 秒`;
            } else {
                const min = Math.ceil(stats.cooldown_remaining_sec / 60);
                statText += ` · 冷却 ${min} 分钟`;
            }
        }
        statsEl.textContent = statText;

        // 列表渲染
        container.innerHTML = logs.map(log => {
            const icon = log.executed ? '💧' : '⛔';
            const cls = log.executed ? 'executed' : 'skipped';
            const reasonShort = log.reason ? log.reason.substring(0, 35) + (log.reason.length > 35 ? '…' : '') : '';
            return `
                <div class="watering-item ${cls}">
                    <div class="watering-main">
                        <span class="watering-icon">${icon}</span>
                        <div class="watering-info">
                            <div class="watering-time">${log.time_str}</div>
                            <div class="watering-reason" title="${log.reason || ''}">${reasonShort}</div>
                        </div>
                    </div>
                    <div class="watering-meta">
                        <span class="watering-duration">${log.pump_duration || 0} 秒</span>
                        <span class="watering-soil">${log.soil_before != null ? log.soil_before.toFixed(0) + '%' : '--'}</span>
                    </div>
                </div>
            `;
        }).join('');
    } catch (e) {
        container.innerHTML = '<div class="loading">暂无浇水记录</div>';
        statsEl.textContent = '';
        console.error('加载浇水历史失败', e);
    }
}

// ===== 获取天气预报 =====
async function loadForecast() {
    const container = document.getElementById('weatherList');
    try {
        const res = await fetch('/api/forecast');
        const data = await res.json();
        if (data.code !== 200) return;

        const forecast = data.forecast || [];
        if (forecast.length === 0) {
            container.innerHTML = '<div class="loading">暂无天气数据</div>';
            return;
        }

        const weatherIcons = {
            '晴': '☀️', '多云': '⛅', '阴': '☁️', '小雨': '🌧️', '中雨': '🌧️',
            '大雨': '⛈️', '雷阵雨': '⛈️', '雪': '❄️', '雾': '🌫️', '未知': '🌡️',
            '晴间多云': '☀️', '局部多云': '⛅',
            '毛毛雨': '🌧️', '阵雨': '🌧️', '强阵雨': '⛈️', '暴雨': '⛈️',
            '雷雨': '⛈️', '雷雨伴冰雹': '⛈️', '强雷雨伴冰雹': '⛈️',
            '小雪': '❄️', '中雪': '❄️', '大雪': '❄️', '雾凇': '🌫️'
        };

        container.innerHTML = forecast.map(day => {
            const icon = weatherIcons[day.text_day] || '🌡️';
            return `
                <div class="weather-day">
                    <div class="weather-day-info">
                        <span class="weather-icon">${icon}</span>
                        <div>
                            <div class="weather-text">${day.text_day}</div>
                            <div class="weather-date">${day.date}</div>
                        </div>
                    </div>
                    <div class="weather-temp">${day.low}° / ${day.high}°</div>
                </div>
            `;
        }).join('');
    } catch (e) {
        container.innerHTML = '<div class="loading" style="color:var(--rose)">获取天气失败</div>';
        console.error('加载天气失败', e);
    }
}

// ===== 刷新数据：清除模拟状态，清空图表，等待新数据 =====
async function resetAndLoadAll() {
    try { await fetch('/api/mock-reset', { method: 'POST' }); } catch(e){}
    // 清空图表和显示
    if (trendChart) {
        trendChart.data.labels = [];
        trendChart.data.datasets[0].data = [];
        trendChart.update();
    }
    // 重置显示为空状态
    document.getElementById('soilMoisture').textContent = '--';
    document.getElementById('temperature').textContent = '--';
    document.getElementById('humidity').textContent = '--';
    document.getElementById('light').textContent = '--';
    document.getElementById('dryRate').textContent = '干燥速率：-- %/天';
    document.getElementById('updateTime').textContent = '已刷新，等待 ESP32 上传新数据...';
    showSensorStatus('empty', '已恢复正常模式，等待 ESP32 上传新数据。');
    // 清除 AI 建议显示
    document.getElementById('adviceText').innerHTML = '<p class="text-sm opacity-60">等待新数据...</p>';
}


async function generateMockDry() {
    const btn = document.getElementById('mockDryBtn');
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = '生成中...';
    try {
        const res = await fetch('/api/mock-dry', { method: 'POST' });
        const data = await res.json();
        if (data.code === 200) {
            await loadAll();
            await loadAdvice(true); // 强制刷新建议
        }
    } catch (e) {
        console.error('模拟干燥失败', e);
    } finally {
        btn.disabled = false;
        btn.textContent = origText;
    }
}

async function generateMockWet() {
    const btn = document.getElementById('mockWetBtn');
    const origText = btn.textContent;
    btn.disabled = true;
    btn.textContent = '生成中...';
    try {
        const res = await fetch('/api/mock-wet', { method: 'POST' });
        const data = await res.json();
        if (data.code === 200) {
            await loadAll();
            await loadAdvice(true); // 强制刷新建议
        }
    } catch (e) {
        console.error('模拟湿润失败', e);
    } finally {
        btn.disabled = false;
        btn.textContent = origText;
    }
}

// ===== 图表主题 =====
function getChartColors() {
    const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
    return {
        border: isDark ? '#52B788' : '#1B4332',
        bg: isDark ? 'rgba(82,183,136,0.12)' : 'rgba(27,67,50,0.08)',
        grid: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.06)',
        text: isDark ? '#A0AAA4' : '#5A625C',
        tooltipBg: isDark ? '#2a2a2a' : '#ffffff',
        tooltipTitle: isDark ? '#E8F0EC' : '#0F1A12',
        tooltipBody: isDark ? '#94A89B' : '#4A5D4F',
        tooltipBorder: isDark ? 'rgba(255,255,255,0.10)' : 'rgba(0,0,0,0.10)'
    };
}

function updateChartTheme() {
    if (!trendChart) return;
    const c = getChartColors();
    const ds = trendChart.data.datasets[0];
    ds.borderColor = c.border;
    ds.backgroundColor = c.bg;
    ds.pointBackgroundColor = c.border;
    trendChart.options.scales.x.ticks.color = c.text;
    trendChart.options.scales.y.ticks.color = c.text;
    trendChart.options.scales.y.grid.color = c.grid;
    // 同步更新 tooltip 颜色（解决 CSS 变量在 canvas 中无效的问题）
    const tooltip = trendChart.options.plugins.tooltip;
    tooltip.backgroundColor = c.tooltipBg;
    tooltip.titleColor = c.tooltipTitle;
    tooltip.bodyColor = c.tooltipBody;
    tooltip.borderColor = c.tooltipBorder;
    trendChart.update('none');
}

// ===== 图表初始化 =====
function initChart() {
    const c = getChartColors();
    const ctx = document.getElementById('trendChart').getContext('2d');
    trendChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [{
                label: '土壤湿度 (%)',
                data: [],
                borderColor: c.border,
                backgroundColor: c.bg,
                borderWidth: 2.5,
                pointRadius: 3,
                pointBackgroundColor: c.border,
                pointBorderColor: 'transparent',
                fill: true,
                tension: 0.4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false },
                tooltip: {
                    backgroundColor: c.tooltipBg,
                    titleColor: c.tooltipTitle,
                    bodyColor: c.tooltipBody,
                    borderColor: c.tooltipBorder,
                    borderWidth: 1,
                    cornerRadius: 12,
                    displayColors: false,
                    padding: 10,
                    titleFont: { size: 13, weight: '600', family: 'DM Sans' },
                    bodyFont: { size: 12, family: 'DM Sans' }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { font: { size: 10, family: 'DM Sans' }, color: c.text, maxRotation: 0, autoSkip: true, maxTicksLimit: 6 }
                },
                y: {
                    beginAtZero: true,
                    max: 100,
                    grid: { color: c.grid },
                    ticks: { font: { size: 10, family: 'DM Sans' }, color: c.text }
                }
            }
        }
    });
}

// ===== 更新图表 =====
function updateChart(history) {
    if (!trendChart || !history.length) return;

    // 采样显示
    const sampled = [];
    history.forEach((item, idx) => {
        if (idx % 2 === 0) sampled.push(item);
    });

    const labels = sampled.map(h => h.time_str);
    trendChart.data.labels = labels;
    trendChart.data.datasets[0].data = sampled.map(h => h.soil_moisture);
    trendChart.update();
}

// ===== 时间格式化 =====
function formatTime(ts) {
    const d = new Date(ts * 1000);
    const MM = (d.getMonth() + 1).toString().padStart(2, '0');
    const DD = d.getDate().toString().padStart(2, '0');
    const hh = d.getHours().toString().padStart(2, '0');
    const mm = d.getMinutes().toString().padStart(2, '0');
    return `${MM}-${DD} ${hh}:${mm}`;
}

// ===== LLM API 配置 =====
let llmPresets = {};

async function loadLLMConfig() {
    try {
        const res = await fetch('/api/llm-config');
        const data = await res.json();
        if (data.code !== 200) return;

        // 保存预设供后续使用
        if (data.presets) {
            llmPresets = data.presets;
        }

        const cfg = data.config;
        const providerSel = document.getElementById('llmProvider');
        const baseUrlInput = document.getElementById('llmBaseUrl');
        const modelInput = document.getElementById('llmModel');
        const hint = document.getElementById('apiKeyHint');

        if (cfg) {
            providerSel.value = cfg.provider || 'custom';
            baseUrlInput.value = cfg.base_url || '';
            modelInput.value = cfg.model || '';
            if (cfg.has_key) {
                hint.textContent = `已配置: ${cfg.api_key_masked}`;
                hint.style.color = 'var(--accent-secondary)';
            } else {
                hint.textContent = '未配置 API Key';
                hint.style.color = 'var(--rose)';
            }
        }
    } catch (e) {
        console.error('加载 LLM 配置失败', e);
    }
}

function onProviderChange() {
    const provider = document.getElementById('llmProvider').value;
    const preset = llmPresets[provider];
    if (preset && preset.base_url) {
        document.getElementById('llmBaseUrl').value = preset.base_url;
    }
    if (preset && preset.model) {
        document.getElementById('llmModel').value = preset.model;
    }
}

async function saveLLMConfig() {
    const btn = document.getElementById('saveLlmBtn');
    const status = document.getElementById('llmStatus');
    const originalText = btn.textContent;

    btn.textContent = '保存中...';
    btn.disabled = true;
    status.textContent = '';

    const provider = document.getElementById('llmProvider').value;
    const apiKey = document.getElementById('llmApiKey').value.trim();
    const baseUrl = document.getElementById('llmBaseUrl').value.trim();
    const model = document.getElementById('llmModel').value.trim();

    // 如果用户没填 API Key 但之前已配置，保持原值（通过留空表示不修改）
    // 但当前实现是整表替换，所以需要前端提示
    if (!apiKey) {
        const hint = document.getElementById('apiKeyHint').textContent;
        if (!hint.includes('已配置')) {
            status.textContent = '请输入 API Key';
            status.style.color = '#c33';
            btn.textContent = originalText;
            btn.disabled = false;
            return;
        }
    }

    try {
        const res = await fetch('/api/llm-config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                provider: provider,
                api_key: apiKey,
                base_url: baseUrl,
                model: model,
                enabled: true
            })
        });
        const data = await res.json();
        if (data.code === 200) {
            status.textContent = '✅ 配置已保存';
            status.style.color = 'var(--accent-secondary)';
            // 刷新显示
            await loadLLMConfig();
            // 清空密码框
            document.getElementById('llmApiKey').value = '';
        } else {
            status.textContent = '❌ 保存失败: ' + (data.msg || '未知错误');
            status.style.color = 'var(--rose)';
        }
    } catch (e) {
        status.textContent = '❌ 网络错误';
        status.style.color = 'var(--rose)';
        console.error('保存 LLM 配置失败', e);
    } finally {
        btn.textContent = originalText;
        btn.disabled = false;
    }
}

function showToast(message, type = 'success') {
    let toast = document.getElementById('appToast');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'appToast';
        toast.style.cssText = 'position:fixed;top:20px;left:50%;transform:translateX(-50%) translateY(-20px);padding:12px 24px;border-radius:12px;font-size:14px;font-weight:600;z-index:9999;opacity:0;transition:all 300ms ease;pointer-events:none;';
        document.body.appendChild(toast);
    }
    toast.textContent = message;
    if (type === 'error') {
        toast.style.background = 'var(--rose-soft)';
        toast.style.color = 'var(--rose)';
        toast.style.border = '1px solid var(--rose)';
    } else {
        toast.style.background = 'var(--accent-glow)';
        toast.style.color = 'var(--accent-primary)';
        toast.style.border = '1px solid var(--accent-secondary)';
    }
    toast.style.backdropFilter = 'blur(8px)';
    requestAnimationFrame(() => {
        toast.style.opacity = '1';
        toast.style.transform = 'translateX(-50%) translateY(0)';
    });
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(-50%) translateY(-20px)';
    }, 2500);
}

async function manualPump() {
    // 前端校验：全自动模式下禁止手动浇水
    if (currentWateringMode === 'auto') {
        alert('当前为全自动浇水模式，禁止手动操作。如需手动浇水，请先切换到手动模式。');
        return;
    }

    const btn = document.getElementById('manualPumpBtn');
    const duration = parseInt(document.getElementById('manualPumpDuration').value, 10) || 5;

    btn.disabled = true;
    btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-droplet"/></svg> 发送中...';

    try {
        const res = await fetch('/api/pump', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ duration: duration })
        });
        const data = await res.json();
        if (data.code === 200) {
            // interval 模式下显示特殊提示
            const isInterval = data.command && data.command.run_mode === 'interval';
            if (isInterval) {
                btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-check"/></svg> 已保存';
                alert(data.msg || '指令已保存，ESP32 将在下次唤醒时执行');
            } else {
                btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-check"/></svg> 已启动 ' + duration + '秒';
                // 设置浇水状态：10秒内显示"正在浇水"，之后显示"无需浇水"
                pumpDisplayState = 'running';
                if (pumpRunningTimer) clearTimeout(pumpRunningTimer);
                pumpRunningTimer = setTimeout(() => {
                    pumpDisplayState = 'done';
                    const waterCmd = document.getElementById('waterCommand');
                    if (waterCmd) waterCmd.innerHTML = '<span class="status-badge green">无需浇水</span>';
                }, 10000);
            }
            setTimeout(() => {
                btn.disabled = false;
                btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-droplet"/></svg> 手动浇水';
            }, 2000);
            await loadStatus();
        } else {
            btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-droplet"/></svg> 失败';
            setTimeout(() => {
                btn.disabled = false;
                btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-droplet"/></svg> 手动浇水';
            }, 2000);
        }
    } catch (e) {
        console.error('手动浇水失败', e);
        btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-droplet"/></svg> 失败';
        setTimeout(() => {
            btn.disabled = false;
            btn.innerHTML = '<svg class="icon" width="16" height="16"><use href="#icon-droplet"/></svg> 手动浇水';
        }, 2000);
    }
}


// ===== 多盆 / 设备 / 摄像头功能（框架预留）=====

function switchPot(potId) {
    currentPotId = potId;
    console.log('[Pot] 切换到花盆', potId);
    // 重新加载当前花盆数据
    if (currentView === 'Sensors') {
        loadLatest();
    }
}

async function loadAllPots() {
    try {
        const res = await fetch('/api/all-latest');
        const data = await res.json();
        if (data.code !== 200) return;
        renderPotsOverview(data.data);
        showAdvancedContent('pots', data.data);
    } catch (e) {
        console.error('加载多盆数据失败', e);
    }
}

function renderPotsOverview(pots) {
    const el = document.getElementById('potsList');
    if (!el) return;
    if (!pots || pots.length === 0) {
        el.innerHTML = '<div class="empty-tip">暂无多盆数据</div>';
        return;
    }
    el.innerHTML = pots.map(p => `
        <div class="pot-row">
            <span class="pot-name">花盆 ${p.pot_id || 1}</span>
            <span class="pot-sm">湿度 ${(p.soil_moisture || 0).toFixed(1)}%</span>
            <span class="pot-pwdi">PWDI ${(p.pwdi || 0).toFixed(0)}</span>
            <span class="pot-status status-badge ${(p.urgency_level || 'good')}">${urgencyText(p.urgency_level)}</span>
        </div>
    `).join('');
}

function urgencyText(level) {
    const map = { urgent: '急需浇水', moderate: '建议浇水', watch: '注意观察', good: '状态良好' };
    return map[level] || level;
}

async function loadImages() {
    try {
        const res = await fetch('/api/images?limit=9');
        const data = await res.json();
        if (data.code !== 200) return;
        renderGallery(data.images);
        showAdvancedContent('images', data.images);
    } catch (e) {
        console.error('加载相册失败', e);
    }
}

function renderGallery(images) {
    const el = document.getElementById('galleryGrid');
    if (!el) return;
    if (!images || images.length === 0) {
        el.innerHTML = '<div class="empty-tip">暂无图片</div>';
        return;
    }
    el.innerHTML = images.map(img => `
        <div class="gallery-item">
            <img src="/api/images/${img.id}" alt="摄像头图片 ${img.id}" loading="lazy">
            <span class="gallery-meta">${formatTime(img.uploaded_at)}</span>
        </div>
    `).join('');
}

async function loadDevices() {
    try {
        const res = await fetch('/api/devices');
        const data = await res.json();
        if (data.code !== 200) return;
        showAdvancedContent('devices', data.devices);
    } catch (e) {
        console.error('加载设备列表失败', e);
    }
}

function showAdvancedContent(type, data) {
    const container = document.getElementById('advancedContent');
    const placeholder = document.getElementById('advancedPlaceholder');
    if (!container || !placeholder) return;
    container.style.display = 'block';

    if (type === 'pots') {
        placeholder.innerHTML = `<strong>多盆数据（${data.length} 盆）</strong><br>具体 UI 可在后续迭代中完善。`;
    } else if (type === 'images') {
        placeholder.innerHTML = `<strong>摄像头相册（${data.length} 张）</strong><br>图片详情见下方“摄像头相册”卡片。`;
    } else if (type === 'devices') {
        placeholder.innerHTML = `<strong>设备列表（${data.length} 台）</strong><br>具体 UI 可在后续迭代中完善。`;
    }
}
