/**
 * app.js — 前端主逻辑（精简版）
 * 职责：事件绑定 + 业务流程控制
 * 依赖：data.js, utils.js, state.js, ui.js（需按此顺序在HTML中加载）
 *
 * 状态流转:
 *   Garden → AdoptPanel → Preview → Identify → IdentifyResult → Generating → SelectPet → Setup → Garden
 *   Garden → PetCard → Preview → Analyzing → Result → Garden
 */

// ==========================================
// 1. 事件绑定
// ==========================================
function bindEvents() {
    // 领养按钮
    $('adoptBtn').addEventListener('click', () => {
        hideOnboarding();
        AppState.hidePetCard();
    });

    // 关闭领养面板
    $('closeAdoptPanel').addEventListener('click', () => {
        AppState.closeOverlay('adoptPanelOverlay');
    });
    $('adoptPanelOverlay').addEventListener('click', (e) => {
        if (e.target === $('adoptPanelOverlay')) AppState.closeOverlay('adoptPanelOverlay');
    });

    // 拍照/上传（领养流程）
    $('homeCameraInput').addEventListener('change', handleImageSelect);
    $('cameraInput').addEventListener('change', handleImageSelect);
    $('uploadInput').addEventListener('change', handleImageSelect);
    $('btnWaterCheckin').addEventListener('click', () => handleCareCheckin('watered'));
    $('btnFertilizeCheckin').addEventListener('click', () => handleCareCheckin('fertilized'));

    // 预览页
    $('btnBackPreview').addEventListener('click', () => {
        AppState.closeOverlay('previewOverlay');
        resetFileInputs();
    });
    $('btnRetake').addEventListener('click', () => {
        AppState.closeOverlay('previewOverlay');
        resetFileInputs();
        if (AppState.currentPetId) {
            setTimeout(() => openPetCard(AppState.currentPetId), 300);
        }
    });
    $('btnAnalyze').addEventListener('click', () => {
        const hasPet = !!AppState.getCurrentPet();
        if (hasPet) {
            startAnalyze();
        } else {
            startIdentify();
        }
    });

    // 识别结果
    $('btnConfirmIdentify').addEventListener('click', () => {
        AppState.closeOverlay('identifyResultOverlay');
        startGenerating();
    });
    $('btnRetryIdentify').addEventListener('click', () => {
        AppState.closeOverlay('identifyResultOverlay');
        AppState.closeOverlay('previewOverlay');
        resetFileInputs();
    });

    // 选择精灵
    $('btnBackSelect').addEventListener('click', () => {
        AppState.closeOverlay('selectPetOverlay');
    });

    // 设定页
    $('petNameInput').addEventListener('input', checkSetupForm);
    $('personalitySelect').addEventListener('change', checkSetupForm);
    $('btnConfirmSetup').addEventListener('click', confirmSetup);

    // 精灵卡片
    $('btnChatPet').addEventListener('click', () => {
        const pet = AppState.getCurrentPet();
        if (!pet) return;
        AppState.hidePetCard();
        openPetChat(pet.id);
    });
    $('btnViewHistory').addEventListener('click', () => {
        AppState.hidePetCard();
        renderHistory();
        AppState.openOverlay('historyPanelOverlay');
    });
    $('btnRename').addEventListener('click', () => {
        const pet = AppState.getCurrentPet();
        if (!pet) return;
        $('renameInput').value = pet.petName || '';
        AppState.hidePetCard();
        AppState.openOverlay('renameOverlay');
    });
    $('btnCancelRename').addEventListener('click', () => AppState.closeOverlay('renameOverlay'));
    $('btnConfirmRename').addEventListener('click', doRename);

    // 拍照检查（从精灵卡片）
    $('cameraInputPopup').addEventListener('change', handleImageSelect);

    // 聊天面板
    $('closeChatPanel').addEventListener('click', () => AppState.closeOverlay('chatPanelOverlay'));
    $('btnChatSend').addEventListener('click', sendChatMessage);
    $('chatInput').addEventListener('keydown', (e) => {
        if (e.key === 'Enter') sendChatMessage();
    });
    $('chatPanelOverlay').addEventListener('click', (e) => {
        if (e.target === $('chatPanelOverlay')) AppState.closeOverlay('chatPanelOverlay');
    });

    // 删除宠物
    $('btnDeletePet').addEventListener('click', () => {
        const pet = AppState.getCurrentPet();
        if (!pet) return;
        $('deletePetTitle').textContent = `确定要告别 "${pet.petName}" 吗？`;
        AppState.hidePetCard();
        AppState.openOverlay('deletePetOverlay');
    });
    $('btnCancelDeletePet').addEventListener('click', () => AppState.closeOverlay('deletePetOverlay'));
    $('btnConfirmDeletePet').addEventListener('click', () => {
        AppState.closeOverlay('deletePetOverlay');
        doDeletePet();
    });
    $('deletePetOverlay').addEventListener('click', (e) => {
        if (e.target === $('deletePetOverlay')) AppState.closeOverlay('deletePetOverlay');
    });

    // 追问界面
    $('btnSkipQuestions').addEventListener('click', () => {
        AppState.closeOverlay('questioningOverlay');
        submitAnswersAndDiagnose({});
    });
    $('btnSubmitAnswers').addEventListener('click', () => {
        AppState.closeOverlay('questioningOverlay');
        submitAnswersAndDiagnose(AppState.currentAnswers);
    });

    // 分析结果返回
    $('btnBackGarden').addEventListener('click', () => {
        AppState.closeOverlay('resultOverlay');
        renderGarden();
    });

    // 历史面板
    $('closeHistoryPanel').addEventListener('click', () => AppState.closeOverlay('historyPanelOverlay'));
    $('historyPanelOverlay').addEventListener('click', (e) => {
        if (e.target === $('historyPanelOverlay')) AppState.closeOverlay('historyPanelOverlay');
    });

    // 设置
    $('btnSettings').addEventListener('click', () => {
        const settings = loadSettings();
        $('timeThemeSelect').value = settings.timeTheme || 'auto';
        $('particlesToggle').checked = settings.particles !== false;
        AppState.openOverlay('settingsPanelOverlay');
    });
    $('closeSettingsPanel').addEventListener('click', () => AppState.closeOverlay('settingsPanelOverlay'));
    $('settingsPanelOverlay').addEventListener('click', (e) => {
        if (e.target === $('settingsPanelOverlay')) AppState.closeOverlay('settingsPanelOverlay');
    });
    $('timeThemeSelect').addEventListener('change', (e) => {
        const settings = loadSettings();
        settings.timeTheme = e.target.value;
        saveSettings(settings);
        updateTimeOverlay();
    });
    $('particlesToggle').addEventListener('change', (e) => {
        const settings = loadSettings();
        settings.particles = e.target.checked;
        saveSettings(settings);
        toggleParticles(e.target.checked);
    });
    $('btnResetAll').addEventListener('click', () => {
        AppState.closeOverlay('settingsPanelOverlay');
        AppState.openOverlay('resetOverlay');
    });

    // 关于
    $('btnAbout').addEventListener('click', () => AppState.openOverlay('aboutPanelOverlay'));
    $('closeAboutPanel').addEventListener('click', () => AppState.closeOverlay('aboutPanelOverlay'));
    $('aboutPanelOverlay').addEventListener('click', (e) => {
        if (e.target === $('aboutPanelOverlay')) AppState.closeOverlay('aboutPanelOverlay');
    });

    // 重置确认
    $('btnCancelReset').addEventListener('click', () => AppState.closeOverlay('resetOverlay'));
    $('btnConfirmReset').addEventListener('click', () => {
        AppState.closeOverlay('resetOverlay');
        doReset();
    });
    $('resetOverlay').addEventListener('click', (e) => {
        if (e.target === $('resetOverlay')) AppState.closeOverlay('resetOverlay');
    });

    // 点击庭院空白处关闭精灵卡片
    $('gardenStage').addEventListener('click', (e) => {
        if (e.target.closest('.sprite-wrap') || e.target.closest('.pet-card-popup')) return;
        AppState.hidePetCard();
    });

    // 窗口大小改变时重定位精灵卡片
    window.addEventListener('resize', () => {
        if (AppState.popupPetId) {
            positionPetCard(AppState.popupPetId);
        }
    });

    // 键盘快捷键
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            const overlays = document.querySelectorAll('.screen-overlay:not(.hidden), .panel-overlay:not(.hidden), .overlay:not(.hidden)');
            if (overlays.length > 0) {
                const topOverlay = overlays[overlays.length - 1];
                if (topOverlay.id === 'petCardPopup') {
                    AppState.hidePetCard();
                } else {
                    topOverlay.classList.add('hidden');
                    document.body.style.overflow = '';
                }
            }
        }
    });
}

// ==========================================
// 2. 图片处理
// ==========================================
function handleImageSelect(e) {
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 16 * 1024 * 1024) {
        showToast('图片太大啦，请压缩后再上传（最大16MB）');
        return;
    }
    const reader = new FileReader();
    reader.onload = (ev) => {
        const dataUrl = ev.target.result;
        AppState.currentImage = dataUrl;
        AppState.currentImageFile = file;
        $('previewImage').src = dataUrl;
        AppState.closeOverlay('adoptPanelOverlay');
        AppState.hidePetCard();
        const hasPet = !!AppState.getCurrentPet();
        $('btnAnalyzeText').textContent = hasPet ? '分析植物状态' : '开始识别';
        AppState.openOverlay('previewOverlay');
        e.target.value = '';
    };
    reader.readAsDataURL(file);
}

function resetFileInputs() {
    ['homeCameraInput', 'cameraInput', 'uploadInput', 'cameraInputPopup'].forEach(id => {
        const el = $(id);
        if (el) el.value = '';
    });
}

// ==========================================
// 2.1 养护打卡
// ==========================================
const CARE_CHECKIN_UI = {
    watered: {
        timeField: 'lastWateredAt',
        thought: '喝到水了，叶子又舒展开了~',
        advice: '已记录浇水。接下来等表层土干了再浇，避免积水。',
        toast: '浇水打卡已记录',
    },
    fertilized: {
        timeField: 'lastFertilizedAt',
        thought: '补充到营养啦，感觉更有力气了~',
        advice: '已记录施肥。近期先观察叶色和新叶，不要连续重肥。',
        toast: '施肥打卡已记录',
    },
};

function setCareButtonsDisabled(disabled) {
    ['btnWaterCheckin', 'btnFertilizeCheckin'].forEach(id => {
        const btn = $(id);
        if (btn) btn.disabled = disabled;
    });
}

function buildCareCheckinPayload(action) {
    const pet = AppState.getCurrentPet();
    const payload = { action };
    if (pet) {
        payload.pet_id = pet.id;
        payload.petName = pet.petName;
        payload.plantName = pet.plantName;
        payload.personality = pet.personality;
        payload.plantProfile = pet.plantProfile || null;
    }
    return payload;
}

function applyCareCheckinToLocal(action, data) {
    const pet = AppState.getCurrentPet();
    const config = CARE_CHECKIN_UI[action];
    if (!pet || !config) return;

    const now = data.recorded_at || new Date().toISOString();
    pet[config.timeField] = now;
    pet.lastStatus = 'happy';
    pet.lastThought = config.thought;
    pet.lastAdvice = config.advice;
    pet.lastInteractedAt = now;
    pet.careMemory = {
        ...(pet.careMemory || {}),
        [config.timeField]: now,
        lastCareActionAt: now,
        lastCareAction: action,
    };
    pet.history = pet.history || [];
    pet.history.push({
        time: now,
        status: 'happy',
        thought: config.thought,
        advice: config.advice,
        image: null,
        type: 'care',
        action: action,
    });
    if (pet.history.length > 30) {
        pet.history = pet.history.slice(-30);
    }
    savePetData(AppState.petsData);
    renderGarden();
}

async function handleCareCheckin(action) {
    const config = CARE_CHECKIN_UI[action];
    if (!config) return;

    if (!AppState.getCurrentPet()) {
        showToast('请先领养一株植物，再记录养护');
        return;
    }

    setCareButtonsDisabled(true);
    try {
        const resp = await fetch('/api/care/checkin', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(buildCareCheckinPayload(action)),
        });
        const data = await resp.json().catch(() => ({}));
        if (!resp.ok || !data.success) {
            throw new Error(data.error || '打卡失败');
        }
        applyCareCheckinToLocal(action, data);
        showToast(config.toast);
    } catch (err) {
        console.error('[CareCheckin] failed:', err);
        showToast(err.message || '打卡失败，请稍后重试');
    } finally {
        setCareButtonsDisabled(false);
    }
}

// ==========================================
// 3. 识别植物流程（领养）
// ==========================================
async function startIdentify() {
    AppState.closeOverlay('previewOverlay');
    AppState.openOverlay('identifyOverlay');

    const pet = AppState.getCurrentPet();
    $('loadingPetImg').src = pet ? resolvePetImage(pet) : PET_PRESETS[0].image;

    const hints = ['观察叶片形状...', '分析茎干结构...', '比对植物图鉴...', '确认品种信息...'];
    const fill = $('loadingFill');
    const hintEl = $('loadingHint');
    let step = 0;

    const progressInterval = setInterval(() => {
        step++;
        const pct = Math.min((step / hints.length) * 100, 100);
        fill.style.width = pct + '%';
        hintEl.textContent = hints[step - 1] || '';

        if (step >= hints.length) {
            clearInterval(progressInterval);
            setTimeout(() => showIdentifyResult(), 400);
        }
    }, 700);
}

async function showIdentifyResult() {
    let result;
    let preliminary = null;

    if (false) {
        result = PLANT_TYPES[Math.floor(Math.random() * PLANT_TYPES.length)];
        preliminary = {
            plant_name: result.name,
            plant_profile: result.desc,
            confidence: 0.85,
            observed_features: ['Mock模式：随机生成的特征'],
            likely_candidates: [],
            uncertainty_reason: '',
            improvement_suggestions: [],
            plantProfile: {
                plantName: result.name,
                confidence: 0.85,
                leafShape: '未知',
                mainColor: '#4caf50',
                potColor: '未见盆器',
                visibleTraits: ['Mock模式：随机生成的特征']
            },
            petStatus: 'happy'
        };
    } else {
        try {
            const formData = new FormData();
            const blob = await fetch(AppState.currentImage).then(r => r.blob());
            formData.append('image', blob, AppState.currentImageFile ? AppState.currentImageFile.name : 'plant.jpg');
            const resp = await fetch('/api/analyze', { method: 'POST', body: formData });
            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            const data = await resp.json();
            preliminary = data.preliminary || {};
            result = {
                name: preliminary.plant_name || '未知植物',
                desc: preliminary.plant_profile || '暂无描述',
                matchPet: matchPlantToPet(preliminary.plant_name)
            };
        } catch (err) {
            console.error('Identify error:', err);
            showToast('识别失败，请检查网络或API配置');
            result = PLANT_TYPES[0];
            preliminary = {
                plant_name: result.name,
                plant_profile: result.desc,
                confidence: 0.0,
                observed_features: [],
                likely_candidates: [],
                uncertainty_reason: 'API调用失败',
                improvement_suggestions: [{issue: '网络错误', suggestion: '请检查网络连接后重试'}],
                plantProfile: {
                    plantName: result.name,
                    confidence: 0.0,
                    leafShape: '未知',
                    mainColor: '#6b7280',
                    potColor: '未见盆器',
                    visibleTraits: []
                },
                petStatus: 'happy'
            };
        }
    }

    AppState.identifyResult = result;
    AppState.identifyPreliminary = preliminary;

    AppState.closeOverlay('identifyOverlay');
    AppState.openOverlay('identifyResultOverlay');
    renderIdentifyDetails(preliminary);
}

// ==========================================
// 4. 生成精灵（诞生动画）
// ==========================================
function startGenerating() {
    AppState.openOverlay('generatingOverlay');
    const plantName = AppState.identifyResult ? AppState.identifyResult.name : '植物';

    const statuses = [
        `正在召唤${plantName}的精灵...`,
        '收集清晨的露珠...',
        '编织阳光的能量...',
        '赋予温柔的心灵...',
        '诞生！'
    ];

    const matchedPetId = AppState.identifyResult ? AppState.identifyResult.matchPet : null;
    const matchedPet = PET_PRESETS.find(p => p.id === matchedPetId) || PET_PRESETS[0];
    $('birthPetImg').src = matchedPet.image;

    const fill = $('birthProgressFill');
    const statusText = $('birthStatus');
    const titleEl = $('birthTitle');
    titleEl.textContent = statuses[0];
    let step = 0;

    const interval = setInterval(() => {
        step++;
        const pct = Math.min((step / statuses.length) * 100, 100);
        fill.style.width = pct + '%';
        statusText.textContent = statuses[step - 1] || '';
        if (titleEl && statuses[step - 1]) titleEl.textContent = statuses[step - 1];

        if (step >= statuses.length) {
            clearInterval(interval);
            setTimeout(() => {
                AppState.closeOverlay('generatingOverlay');
                AppState.selectedPet = matchedPet;
                $('setupPetImage').src = matchedPet.image;
                $('setupTypeName').textContent = `${plantName}专属精灵`;
                AppState.openOverlay('setupOverlay');
            }, 500);
        }
    }, 700);
}

// ==========================================
// 5. 设定页
// ==========================================
function checkSetupForm() {
    const name = $('petNameInput').value.trim();
    const personality = $('personalitySelect').value;
    $('btnConfirmSetup').disabled = !(name.length > 0 && personality);
}

function buildPlantProfileForFactory() {
    const pre = AppState.identifyPreliminary || {};
    const result = AppState.identifyResult || {};
    const detectedProfile = pre.plantProfile || {};
    const confidence = detectedProfile.confidence !== undefined && detectedProfile.confidence !== null
        ? detectedProfile.confidence
        : (pre.confidence || null);
    return {
        plantName: detectedProfile.plantName || pre.plant_name || result.name || '未知植物',
        plantProfile: pre.plant_profile || result.desc || '',
        confidence: confidence,
        leafShape: detectedProfile.leafShape || '未知',
        mainColor: detectedProfile.mainColor || pre.main_color || '#6b7280',
        potColor: detectedProfile.potColor || '未见盆器',
        visibleTraits: detectedProfile.visibleTraits || pre.observed_features || [],
        likelyCandidates: pre.likely_candidates || [],
        uncertaintyReason: pre.uncertainty_reason || '',
        petStatus: pre.petStatus || 'happy'
    };
}

async function requestStageOnePet(name, personality, plantProfile) {
    const resp = await fetch('/api/pets/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            petName: name,
            personality: personality,
            plantProfile: plantProfile,
            mainColor: plantProfile.mainColor || null
        })
    });
    if (!resp.ok) throw new Error('HTTP ' + resp.status);
    return await resp.json();
}

async function confirmSetup() {
    const name = $('petNameInput').value.trim();
    const personality = $('personalitySelect').value;
    if (!name || !personality || !AppState.selectedPet) return;

    const confirmBtn = $('btnConfirmSetup');
    const originalText = confirmBtn.textContent;
    confirmBtn.disabled = true;
    confirmBtn.textContent = '正在生成专属形象...';

    const now = new Date().toISOString();
    const persona = PERSONALITY_CONFIG[personality];
    const plantProfile = buildPlantProfileForFactory();
    let factoryResult = null;

    try {
        factoryResult = await requestStageOnePet(name, personality, plantProfile);
    } catch (err) {
        console.warn('[PetFactory] stage-1 generate failed, using local fallback:', err);
        showToast('专属资产生成失败，已使用演示资产兜底');
    }

    const generatedPet = factoryResult && factoryResult.petData ? factoryResult.petData : null;
    const generatedStates = factoryResult && factoryResult.manifest ? factoryResult.manifest.states : null;
    const fallbackPetId = generatedPet ? generatedPet.fallbackPetId : (matchPlantToPet(plantProfile.plantName) || 'greenie');
    const fallbackPreset = PET_PRESETS.find(p => p.id === fallbackPetId) || AppState.selectedPet || PET_PRESETS[0];
    const petId = generatedPet ? generatedPet.petId : generateId();

    const usedPositions = (AppState.petsData.pets || []).map(p => p.gardenPos);
    let pos = fallbackPreset.gardenPos;
    const offset = (AppState.petsData.pets || []).length * 8;
    pos = { left: Math.min(pos.left + offset, 80), top: pos.top };

    const newPet = {
        id: petId,
        petUuid: generatedPet ? generatedPet.petUuid : petId,
        petName: name,
        personality: generatedPet ? generatedPet.personality : personality,
        petImage: generatedPet ? generatedPet.petImage : fallbackPreset.image,
        petType: generatedPet ? generatedPet.petType : `${plantProfile.plantName}专属精灵`,
        presetId: fallbackPreset.id,
        fallbackPetId: fallbackPetId,
        plantName: generatedPet ? generatedPet.plantName : plantProfile.plantName,
        plantProfile: generatedPet ? generatedPet.plantProfile : plantProfile,
        assetPack: generatedPet ? {
            ...(generatedPet.assetPack || {}),
            ...(generatedStates ? { states: generatedStates } : {}),
        } : null,
        gardenPos: pos,
        createdAt: now,
        lastStatus: 'happy',
        lastThought: persona.greeting,
        lastAdvice: '你的植物伙伴已经入住庭院了，点击它可以查看状态和互动！',
        lastPhoto: null,
        lastWateredAt: generatedPet ? generatedPet.lastWateredAt : null,
        history: [{
            time: now,
            status: 'happy',
            thought: persona.greeting,
            advice: '你的植物伙伴已经入住庭院了，点击它可以查看状态和互动！',
            image: null
        }]
    };

    AppState.petsData.pets.push(newPet);
    AppState.setCurrentPet(petId);
    savePetData(AppState.petsData);

    AppState.closeOverlay('setupOverlay');
    $('petNameInput').value = '';
    $('personalitySelect').value = '';
    confirmBtn.textContent = originalText;
    $('btnConfirmSetup').disabled = true;

    renderGarden();
    showToast(`${name} 已经成为你的植物伙伴啦！`);
    syncToDesktopPet();

    setTimeout(() => {
        const sprite = document.querySelector(`.sprite-wrap[data-pet-id="${petId}"]`);
        if (sprite) {
            sprite.style.animation = 'birthPop 0.8s ease';
            setTimeout(() => { sprite.style.animation = ''; }, 800);
        }
    }, 100);
}

// ==========================================
// 6. 分析流程（从精灵卡片触发）
// ==========================================
async function startAnalyze() {
    AppState.hidePetCard();
    AppState.closeOverlay('previewOverlay');
    AppState.openOverlay('analyzingOverlay');

    const pet = AppState.getCurrentPet();
    $('analyzeTitle').textContent = pet ? `正在倾听${pet.petName}的心声...` : '正在分析植物状态...';
    $('analyzePetImg').src = pet ? resolvePetImage(pet) : '';

    animateAnalyzeProgress();

    try {
        if (false) {
            await delay(2500);
            const result = generateMockResult();
            AppState.diagnosisResult = result;
            renderResult(result);
            AppState.closeOverlay('analyzingOverlay');
            AppState.openOverlay('resultOverlay');
            return;
        }

        // 真实链路：Step 1 调用 /api/analyze
        const formData = new FormData();
        const blob = await fetch(AppState.currentImage).then(r => r.blob());
        formData.append('image', blob, AppState.currentImageFile ? AppState.currentImageFile.name : 'plant.jpg');
        const resp = await fetch('/api/analyze', { method: 'POST', body: formData });
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        const data = await resp.json();

        // 保存 session_id 用于后续 diagnose
        AppState.sessionId = data.session_id;

        // Step 2: 判断是否需要追问
        if (data.need_questions && data.questions && data.questions.length > 0) {
            AppState.currentQuestions = data.questions;
            AppState.closeOverlay('analyzingOverlay');
            renderQuestions(data.questions);
            AppState.openOverlay('questioningOverlay');
            return;
        }

        // 不需要追问，直接走 diagnose（空 answers）
        await submitAnswersAndDiagnose({});

    } catch (err) {
        console.error('Analyze error:', err);
        showToast('分析出错了，请重试');
        AppState.closeOverlay('analyzingOverlay');
    }
}

// Step 3: 提交回答并获取完整诊断
async function submitAnswersAndDiagnose(answers) {
    AppState.closeOverlay('questioningOverlay');
    AppState.openOverlay('analyzingOverlay');
    $('analyzeTitle').textContent = '正在生成诊断报告...';
    animateAnalyzeProgress();

    try {
        const resp = await fetch('/api/diagnose', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                session_id: AppState.sessionId,
                answers: answers,
                pet_id: AppState.currentPetId
            })
        });
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        const data = await resp.json();

        // 将后端完整诊断转换为前端格式
        const result = backendDiagnosisToResult(data);
        AppState.diagnosisResult = result;
        renderResult(result);
        AppState.closeOverlay('analyzingOverlay');
        AppState.openOverlay('resultOverlay');

    } catch (err) {
        console.error('Diagnose error:', err);
        showToast('诊断出错了，请重试');
        AppState.closeOverlay('analyzingOverlay');
    }
}

// 将后端 /api/diagnose 返回格式转换为前端结果格式
function backendDiagnosisToResult(data) {
    const diagnosis = data.diagnosis || {};
    const persona = data.persona || {};
    const treatment = data.treatment || {};

    const severityMap = {
        '健康': 'happy', '轻微': 'sick', '中等': 'sick',
        '严重': 'dying', '危重': 'dying'
    };
    const statusKey = diagnosis.petStatus || severityMap[diagnosis.severity] || 'sick';

    // 优先使用后端返回的 persona 文案
    const thought = persona.monologue || diagnosis.diagnosis || '暂无诊断说明';

    // 构建养护建议文本
    let advice = '';
    if (treatment.steps && treatment.steps.length > 0) {
        advice = treatment.steps.map((s, i) => `${i + 1}. ${s.action}（${s.reason}）`).join('\n');
        if (treatment.prevention && treatment.prevention.length > 0) {
            advice += '\n\n预防措施：' + treatment.prevention.join('；');
        }
    } else {
        advice = diagnosis.diagnosis || ADVICE_TEMPLATES[statusKey] || ADVICE_TEMPLATES.happy;
    }

    return {
        status: statusKey,
        thought: thought,
        advice: advice,
        plant_name: diagnosis.plant_name || '未知植物',
        plantProfile: diagnosis.plantProfile || null,
        backendData: data  // 保留原始数据供后续使用
    };
}

function animateAnalyzeProgress() {
    const fill = $('analyzeFill');
    fill.style.width = '0%';
    let p = 0;
    const interval = setInterval(() => {
        if ($('analyzingOverlay').classList.contains('hidden')) {
            clearInterval(interval);
            return;
        }
        p += Math.random() * 12;
        if (p > 92) p = 92;
        fill.style.width = p + '%';
    }, 300);
}

function generateMockResult() {
    const statuses = Object.keys(STATUS_MAP);
    const randomStatus = statuses[Math.floor(Math.random() * (statuses.length - 1))];
    const d = AppState.getCurrentPet();
    const personality = d ? d.personality : '温柔';
    const thoughts = THOUGHT_TEMPLATES[personality][randomStatus] || THOUGHT_TEMPLATES['温柔'].happy;
    const thought = thoughts[Math.floor(Math.random() * thoughts.length)];
    return {
        status: randomStatus,
        thought: thought,
        advice: ADVICE_TEMPLATES[randomStatus] || ADVICE_TEMPLATES.happy,
        plant_name: d ? d.plantName : '绿萝',
    };
}

function preliminaryToResult(pre) {
    const severityMap = {
        '健康': 'happy', '轻微': 'sick', '中等': 'sick',
        '严重': 'dying', '危重': 'dying'
    };
    const statusKey = pre.petStatus || severityMap[pre.severity] || 'sick';
    const pet = AppState.getCurrentPet();
    const personality = pet ? pet.personality : '温柔';
    const thoughts = THOUGHT_TEMPLATES[personality][statusKey] || THOUGHT_TEMPLATES['温柔'].happy;
    const thought = thoughts[Math.floor(Math.random() * thoughts.length)];
    return {
        status: statusKey,
        thought: thought,
        advice: pre.diagnosis || ADVICE_TEMPLATES[statusKey] || ADVICE_TEMPLATES.happy,
        plant_name: pre.plant_name || '未知植物'
    };
}


// ==========================================
// 7. 删除单个宠物
// ==========================================
async function doDeletePet() {
    const pet = AppState.getCurrentPet();
    if (!pet) return;
    const petId = pet.id;
    const petName = pet.petName;

    // 1. 从数据中移除
    AppState.petsData.pets = AppState.petsData.pets.filter(p => p.id !== petId);

    // 2. 更新当前宠物ID
    if (AppState.currentPetId === petId) {
        AppState.currentPetId = AppState.petsData.pets.length > 0 ? AppState.petsData.pets[0].id : null;
        AppState.petsData.currentPetId = AppState.currentPetId;
    }
    // 3. 保存到 localStorage
    savePetData(AppState.petsData);

    // 4. 调用后端删除记忆（非阻塞）
    try {
        await fetch(`/api/pet/${petId}/delete`, { method: 'POST' });
    } catch (e) {
        console.warn('[Delete] 后端删除失败:', e);
    }

    // 5. 更新UI
    AppState.hidePetCard();
    renderGarden();
    showToast(`${petName} 已经离开了庭院`);
    syncToDesktopPet();
}


// ==========================================
// 8. Web 前端聊天功能
// ==========================================
let _chatPetId = null;
let _chatLoading = false;

async function openPetChat(petId) {
    const pet = AppState.petsData.pets.find(p => p.id === petId);
    if (!pet) return;
    _chatPetId = petId;

    $('chatPanelPetName').textContent = pet.petName || '植物精灵';
    $('chatPanelStatus').textContent = (pet.plantName || '未知植物') + ' · ' + (pet.personality || '温柔') + '型';
    $('chatMessages').innerHTML = '';
    $('chatInput').value = '';

    AppState.openOverlay('chatPanelOverlay');
    $('chatInput').focus();

    // 加载历史
    try {
        const resp = await fetch(`/api/pet/${petId}/history?limit=30`);
        if (!resp.ok) return;
        const data = await resp.json();
        const conversations = data.conversations || [];
        for (const entry of conversations) {
            if (entry.type === 'chat') {
                if (entry.user_message) addChatMessage(entry.user_message, true);
                if (entry.ai_response) addChatMessage(entry.ai_response, false);
            }
        }
    } catch (e) {
        console.warn('[Chat] 加载历史失败:', e);
    }
}

function addChatMessage(text, isUser) {
    const container = $('chatMessages');
    const wrap = document.createElement('div');
    wrap.className = 'chat-msg ' + (isUser ? 'user' : 'assistant');

    const sender = document.createElement('div');
    sender.className = 'chat-msg-sender';
    sender.textContent = isUser ? '主人' : ($('chatPanelPetName').textContent || '植物精灵');

    const bubble = document.createElement('div');
    bubble.className = 'chat-msg-bubble';
    bubble.textContent = text;

    wrap.appendChild(sender);
    wrap.appendChild(bubble);
    container.appendChild(wrap);
    container.scrollTop = container.scrollHeight;
}

function addChatLoading() {
    const container = $('chatMessages');
    const div = document.createElement('div');
    div.className = 'chat-loading';
    div.id = 'chatLoadingIndicator';
    div.textContent = '植物伙伴正在思考...';
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
}

function removeChatLoading() {
    const el = $('chatLoadingIndicator');
    if (el) el.remove();
}

async function sendChatMessage() {
    const input = $('chatInput');
    const text = input.value.trim();
    if (!text || _chatLoading || !_chatPetId) return;

    const pet = AppState.petsData.pets.find(p => p.id === _chatPetId);
    if (!pet) return;

    _chatLoading = true;
    input.value = '';
    $('btnChatSend').disabled = true;

    addChatMessage(text, true);
    addChatLoading();

    try {
        const resp = await fetch(`/api/pet/${_chatPetId}/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: text,
                pet_name: pet.petName,
                plant_name: pet.plantName,
                personality: pet.personality,
            })
        });
        removeChatLoading();
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        const data = await resp.json();
        let reply = data.reply || '...';
        if (data.action) reply += ` （${data.action}）`;
        addChatMessage(reply, false);

        // 更新本地情绪状态
        if (data.mood && pet) {
            pet.lastMood = data.mood;
        }
    } catch (e) {
        removeChatLoading();
        console.error('[Chat] 发送失败:', e);
        addChatMessage('网络好像不太稳定...再试一次？', false);
    } finally {
        _chatLoading = false;
        $('btnChatSend').disabled = false;
        $('chatInput').focus();
    }
}
