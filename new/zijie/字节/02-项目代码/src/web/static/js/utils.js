/**
 * utils.js — 通用工具函数与设置管理
 * 无业务逻辑，纯辅助函数
 */

// ==========================================
// DOM 快捷选择器
// ==========================================
const $ = id => document.getElementById(id);

// ==========================================
// 基础工具
// ==========================================
function generateId() {
    return Date.now().toString(36) + Math.random().toString(36).substr(2, 5);
}

function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

function formatDate(isoString) {
    const d = new Date(isoString);
    return d.toLocaleDateString('zh-CN', { month: 'short', day: 'numeric' });
}

function formatTime(isoString) {
    const d = new Date(isoString);
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
}

function getDaysSince(isoString) {
    const start = new Date(isoString);
    const now = new Date();
    return Math.floor((now - start) / (1000 * 60 * 60 * 24));
}

function showToast(msg) {
    const toast = $('toast');
    toast.textContent = msg;
    toast.classList.add('show');
    setTimeout(() => toast.classList.remove('show'), 2800);
}

// ==========================================
// 时间/天气主题
// ==========================================
function getCurrentHour() {
    return new Date().getHours();
}

function getTimeTheme() {
    const saved = loadSettings();
    if (saved.timeTheme && saved.timeTheme !== 'auto') return saved.timeTheme;
    const h = getCurrentHour();
    if (h >= 6 && h < 9) return 'dawn';
    if (h >= 9 && h < 16) return 'day';
    if (h >= 16 && h < 19) return 'dusk';
    return 'night';
}

function updateTimeOverlay() {
    const theme = getTimeTheme();
    const overlay = $('timeOverlay');
    overlay.className = 'time-overlay';
    if (theme === 'dusk') overlay.classList.add('dusk');
    if (theme === 'night') overlay.classList.add('night');

    const weatherBadge = $('weatherBadge');
    const weatherMap = {
        dawn: '🌅 清晨', day: '☀️ 晴朗', dusk: '🌇 黄昏', night: '🌙 夜晚'
    };
    if (weatherBadge) weatherBadge.textContent = weatherMap[theme] || '☀️ 晴朗';
}

// ==========================================
// 设置管理（localStorage）
// ==========================================
function loadSettings() {
    try {
        const raw = localStorage.getItem('plant_garden_settings');
        return raw ? JSON.parse(raw) : {};
    } catch (e) {
        return {};
    }
}

function saveSettings(settings) {
    localStorage.setItem('plant_garden_settings', JSON.stringify(settings));
}

// ==========================================
// 植物-精灵匹配
// ==========================================
function matchPlantToPet(plantName) {
    if (!plantName || plantName === '无法确定' || plantName.includes('无法') || plantName.includes('Unknown')) {
        return null;
    }
    const normalizedName = String(plantName).toLowerCase();
    for (const pet of PET_PRESETS) {
        for (const tag of pet.tags) {
            if (normalizedName.includes(String(tag).toLowerCase())) return pet.id;
        }
    }
    return null;
}

function matchPetFromProfile(pet) {
    if (!pet) return null;
    const profile = pet.plantProfile || {};
    const botanicalPieces = [
        pet.plantName,
        profile.plantName,
        profile.plantProfile,
        profile.leafShape,
        ...(Array.isArray(profile.visibleTraits) ? profile.visibleTraits : []),
        ...(Array.isArray(profile.likelyCandidates)
            ? profile.likelyCandidates.flatMap(c => typeof c === 'object' ? [c.name, c.reason] : [c])
            : []),
    ].filter(Boolean);
    return matchPlantToPet(botanicalPieces.join(' ')) || matchPlantToPet(pet.petType || '');
}

function normalizeStatusKey(status) {
    const key = (status || 'happy').toString().trim();
    const aliases = {
        healthy: 'happy',
        sad: 'dying',
        sleepy: 'sleep',
        sleeping: 'sleep',
        ill: 'sick',
        critical: 'dying',
    };
    return aliases[key] || key || 'happy';
}

function getPetAssetFamily(pet) {
    if (!pet) return 'greenie';
    const matchedFromProfile = matchPetFromProfile(pet);
    if (matchedFromProfile) return matchedFromProfile;
    if (pet.fallbackPetId) return pet.fallbackPetId;
    if (pet.presetId) return pet.presetId;
    if (pet.assetPack && pet.assetPack.assetFamily) return pet.assetPack.assetFamily;
    return pet.id || 'greenie';
}

function resolvePetImage(pet, status) {
    const statusKey = normalizeStatusKey(status || (pet && pet.lastStatus) || 'happy');
    const family = getPetAssetFamily(pet);
    const assetPack = pet && pet.assetPack;
    const packedStates = assetPack && assetPack.states;
    const packedFamily = assetPack && assetPack.assetFamily;
    if (packedStates && (!packedFamily || packedFamily === family) && packedStates[statusKey]) {
        return packedStates[statusKey];
    }

    const familyImages = PET_STATUS_IMAGES[family] || PET_STATUS_IMAGES.greenie;
    return familyImages[statusKey] || familyImages.happy || (pet && pet.petImage) || PET_PRESETS[0].image;
}

// ==========================================
// 记忆问候生成
// ==========================================
function buildMemoryGreeting(personality, timeSince, statusKey) {
    const p = personality || '温柔';
    const isLongTime = timeSince && (
        timeSince.includes('天') || timeSince.includes('周') ||
        timeSince.includes('月') || timeSince.includes('年')
    );
    const isVeryShort = timeSince === '刚刚' || (timeSince && timeSince.includes('分钟'));

    const greetings = {
        '温柔': {
            long: `你都有${timeSince}没来看我了，我好想你呀~ `,
            short: `你又来啦！我好开心~ `,
            default: `欢迎回来~ `,
        },
        '活泼': {
            long: `啊啊啊！你${timeSince}都没来看我了！！我超想你的！！`,
            short: `耶耶耶！你又来了！！今天超幸运的！！`,
            default: `哈喽哈喽！欢迎回来！！`,
        },
        '傲娇': {
            long: `哼...你还知道来啊，都${timeSince}没见影了。`,
            short: `...怎么又来了。我才没有高兴。`,
            default: `...来了啊。`,
        },
        '高冷': {
            long: `${timeSince}。`,
            short: `来了。`,
            default: `。`,
        },
        '治愈': {
            long: `你${timeSince}没来了，我一直在这里等你✨ `,
            short: `你又来啦！今天的阳光因为你更温暖了✨ `,
            default: `欢迎回来✨ `,
        },
    };

    const config = greetings[p] || greetings['温柔'];
    if (isLongTime) return config.long;
    if (isVeryShort) return config.short;
    return config.default;
}
