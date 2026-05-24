/**
 * state.js — 应用状态管理与 localStorage 持久化
 * 包含：AppState、数据加载/保存、初始化
 */

// ==========================================
// 应用状态
// ==========================================
const AppState = {
    currentScreen: 'garden',
    initialized: false,
    sessionId: null,
    currentImage: null,
    currentImageFile: null,
    selectedPet: null,
    petsData: null,        // { version: 2, currentPetId, pets: [] }
    currentPetId: null,
    diagnosisResult: null,
    identifyResult: null,
    identifyPreliminary: null,
    currentQuestions: [],
    currentAnswers: {},
    popupPetId: null,

    openOverlay(id) {
        const el = $(id);
        if (el) {
            el.classList.remove('hidden');
            document.body.style.overflow = 'hidden';
        }
    },

    closeOverlay(id) {
        const el = $(id);
        if (el) {
            el.classList.add('hidden');
            const anyOpen = document.querySelector('.screen-overlay:not(.hidden), .panel-overlay:not(.hidden), .overlay:not(.hidden)');
            if (!anyOpen) document.body.style.overflow = '';
        }
    },

    closeAllOverlays() {
        document.querySelectorAll('.screen-overlay, .panel-overlay, .overlay').forEach(el => el.classList.add('hidden'));
        document.body.style.overflow = '';
    },

    getCurrentPet() {
        if (!this.petsData || !this.petsData.pets) return null;
        return this.petsData.pets.find(p => p.id === this.currentPetId) || null;
    },

    setCurrentPet(petId) {
        this.currentPetId = petId;
        if (this.petsData) {
            this.petsData.currentPetId = petId;
            savePetData(this.petsData);
        }
    },

    hidePetCard() {
        const popup = $('petCardPopup');
        if (popup) popup.classList.add('hidden');
        this.popupPetId = null;
    }
};

// ==========================================
// localStorage 持久化
// ==========================================
function loadPetData() {
    try {
        const raw = localStorage.getItem(CONFIG.STORAGE_KEY);
        if (!raw) return null;
        const data = JSON.parse(raw);
        if (!data.version && data.petName) {
            // 兼容旧格式
            const petId = generateId();
            return {
                version: 2,
                currentPetId: petId,
                pets: [{ ...data, id: petId, gardenPos: PET_PRESETS[0].gardenPos }]
            };
        }
        return data;
    } catch (e) {
        console.warn('loadPetData failed', e);
        return null;
    }
}

function savePetData(data) {
    try {
        const slim = JSON.parse(JSON.stringify(data));
        if (slim.pets) {
            slim.pets.forEach(p => {
                p.lastPhoto = null;
                if (p.history) p.history.forEach(h => { h.image = null; });
            });
        }
        localStorage.setItem(CONFIG.STORAGE_KEY, JSON.stringify(slim));

        // Sync to backend
        if (window._syncTimeout) clearTimeout(window._syncTimeout);
        window._syncTimeout = setTimeout(() => {
            fetch('/api/garden/state', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(slim)
            }).catch(e => console.warn('Sync to backend failed', e));
        }, 500);

    } catch (e) {
        console.error('savePetData failed', e);
        if (e.name === 'QuotaExceededError') {
            showToast('存储空间不足，历史记录可能无法完全保存');
        }
    }
}

function clearPetData() {
    localStorage.removeItem(CONFIG.STORAGE_KEY);
}

// ==========================================
// 初始化
// ==========================================
async function initApp() {
    const start = () => {
        if (AppState.initialized) return;

        try {
            const requiredFns = [
                'bindEvents',
                'renderGarden',
                'updateTimeOverlay',
                'initParticles',
                'checkOnboarding',
            ];
            const missing = requiredFns.filter(name => typeof window[name] !== 'function');
            if (missing.length > 0) {
                throw new Error(`启动依赖未加载：${missing.join(', ')}`);
            }

            const stored = loadPetData();
            AppState.petsData = stored && Array.isArray(stored.pets)
                ? stored
                : { version: 2, currentPetId: null, pets: [] };
            AppState.petsData.version = AppState.petsData.version || 2;

            const currentExists = AppState.petsData.pets.some(p => p.id === AppState.petsData.currentPetId);
            AppState.currentPetId = currentExists
                ? AppState.petsData.currentPetId
                : (AppState.petsData.pets[0] ? AppState.petsData.pets[0].id : null);
            AppState.petsData.currentPetId = AppState.currentPetId;

            AppState.closeAllOverlays();
            bindEvents();
            updateTimeOverlay();
            renderGarden();
            checkOnboarding();
            initParticles();

            AppState.initialized = true;
            window.PlantGardenAppReady = true;
            console.info('[PlantGarden] initialized');

            if (AppState.currentPetId && typeof window.syncToDesktopPet === 'function') {
                syncToDesktopPet();
            }
        } catch (e) {
            console.error('[PlantGarden] init failed:', e);
            const message = `页面初始化失败：${e.message}`;
            if ($('toast')) {
                showToast(message);
            } else {
                alert(`${message}\n${e.stack || ''}`);
            }
        }
    };

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start, { once: true });
    } else {
        start();
    }
}

initApp();
