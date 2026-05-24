/**
 * ui.js — 所有 UI 渲染与更新函数
 * 包含：庭院渲染、精灵卡片、历史记录、结果展示、粒子系统等
 */

// ==========================================
// 1. 庭院渲染
// ==========================================
function renderGarden() {
    const layer = $('spritesLayer');
    layer.innerHTML = '';

    const data = AppState.petsData;
    const hasPets = data && data.pets && data.pets.length > 0;

    if (!hasPets) {
        $('emptyState').classList.remove('hidden');
        $('adoptBtn').style.display = '';
        updateBottomBar();
        return;
    }

    $('emptyState').classList.add('hidden');
    $('adoptBtn').style.display = '';

    data.pets.forEach((pet, idx) => {
        const preset = PET_PRESETS.find(p => p.id === pet.presetId) || PET_PRESETS[0];
        const pos = pet.gardenPos || preset.gardenPos || { left: 30 + idx * 15, top: 50 };
        const statusKey = pet.lastStatus || 'happy';
        const statusInfo = STATUS_MAP[statusKey] || STATUS_MAP.happy;

        const wrap = document.createElement('div');
        wrap.className = 'sprite-wrap';
        wrap.style.left = pos.left + '%';
        wrap.style.top = pos.top + '%';
        wrap.dataset.petId = pet.id;

        const img = document.createElement('img');
        img.className = 'sprite-img';
        img.src = resolvePetImage(pet, statusKey);
        img.alt = pet.petName;

        if (statusKey !== 'happy') {
            img.style.animationDuration = '6s, 4.5s';
            img.style.filter = 'drop-shadow(0 4px 12px rgba(45,37,24,0.2)) saturate(0.85)';
        }

        const nameTag = document.createElement('div');
        nameTag.className = 'sprite-name-tag';
        nameTag.textContent = pet.petName;

        wrap.appendChild(img);
        wrap.appendChild(nameTag);

        if (statusKey !== 'happy') {
            const statusIcon = document.createElement('div');
            statusIcon.className = 'sprite-status-icon';
            statusIcon.textContent = statusInfo.emoji;
            statusIcon.title = statusInfo.label;
            wrap.appendChild(statusIcon);
        }

        wrap.addEventListener('click', (e) => {
            e.stopPropagation();
            openPetCard(pet.id);
        });

        layer.appendChild(wrap);
    });

    updateBottomBar();
}

function updateBottomBar() {
    const data = AppState.petsData;
    const count = data && data.pets ? data.pets.length : 0;

    let days = 0;
    if (data && data.pets && data.pets.length > 0) {
        const oldest = data.pets.reduce((min, p) =>
            new Date(p.createdAt) < new Date(min.createdAt) ? p : min
        );
        days = getDaysSince(oldest.createdAt);
    }

    $('companionshipDays').textContent = `已陪伴 ${days} 天`;
    $('petCount').textContent = `花园里有 ${count} 位伙伴`;
}

// ==========================================
// 2. 精灵信息卡片
// ==========================================
async function openPetCard(petId) {
    const pet = AppState.petsData.pets.find(p => p.id === petId);
    if (!pet) return;

    AppState.popupPetId = petId;
    AppState.setCurrentPet(petId);

    const statusKey = pet.lastStatus || 'happy';
    const statusInfo = STATUS_MAP[statusKey] || STATUS_MAP.happy;
    const days = getDaysSince(pet.createdAt);

    let timeSince = null;
    let visitCount = pet.visitCount || 0;
    try {
        const resp = await fetch(`/api/pet/${petId}/visit`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                plant_name: pet.plantName,
                pet_name: pet.petName,
                personality: pet.personality
            })
        });
        if (resp.ok) {
            const mem = await resp.json();
            timeSince = mem.time_since;
            visitCount = mem.visit_count;
            pet.lastVisitAt = new Date().toISOString();
            pet.visitCount = visitCount;
            savePetData(AppState.petsData);
        }
    } catch (e) {
        console.warn('[Visit API] 失败:', e);
    }

    $('popupPetImage').src = resolvePetImage(pet, statusKey);
    $('popupPetName').textContent = pet.petName;
    $('popupPetType').textContent = pet.plantName || '未知植物';
    $('popupPersonality').textContent = (pet.personality || '温柔') + '型';

    const dot = $('popupStatusDot');
    dot.className = 'status-dot ' + statusInfo.dotClass;
    $('popupStatusText').textContent = statusInfo.label;

    let companionshipText = `已陪伴 ${days} 天`;
    if (timeSince) {
        companionshipText += ` · 上次查看：${timeSince}`;
    }
    $('popupCompanionship').textContent = companionshipText;

    let thoughtText = pet.lastThought || '...';
    if (timeSince && visitCount > 1) {
        const memoryGreeting = buildMemoryGreeting(pet.personality, timeSince, statusKey);
        if (memoryGreeting && !thoughtText.includes('上次') && !thoughtText.includes('来看')) {
            thoughtText = memoryGreeting + ' ' + thoughtText;
        }
    }
    $('popupThought').textContent = thoughtText;

    const popup = $('petCardPopup');
    popup.classList.remove('hidden');

    const arrow = popup.querySelector('.pet-card-arrow');
    arrow.style.borderBottom = '10px solid var(--warm-white)';
    arrow.style.borderTop = 'none';
    arrow.style.marginTop = '';
    arrow.style.marginBottom = '';

    positionPetCard(petId);
}

function positionPetCard(petId) {
    const popup = $('petCardPopup');
    const spriteWrap = document.querySelector(`.sprite-wrap[data-pet-id="${petId}"]`);
    if (!spriteWrap || !popup) return;

    const rect = spriteWrap.getBoundingClientRect();
    const popupWidth = 320;
    const popupHeight = popup.offsetHeight || 360;

    let left = rect.left + rect.width / 2 - 40;
    let top = rect.bottom + 12;

    if (left + popupWidth > window.innerWidth - 20) {
        left = window.innerWidth - popupWidth - 20;
    }
    if (left < 20) left = 20;
    const arrow = popup.querySelector('.pet-card-arrow');
    if (top + popupHeight > window.innerHeight - 20) {
        top = rect.top - popupHeight - 12;
        arrow.style.borderBottom = '10px solid var(--warm-white)';
        arrow.style.borderTop = 'none';
        arrow.style.marginTop = '';
    } else {
        arrow.style.borderTop = '10px solid var(--warm-white)';
        arrow.style.borderBottom = 'none';
        arrow.style.marginBottom = '';
    }

    popup.style.left = left + 'px';
    popup.style.top = top + 'px';
}

function doRename() {
    const name = $('renameInput').value.trim();
    if (!name) return;
    const pet = AppState.getCurrentPet();
    if (!pet) return;

    pet.petName = name;
    savePetData(AppState.petsData);
    AppState.closeOverlay('renameOverlay');
    renderGarden();
    showToast('改名成功！');
    syncToDesktopPet();
}

// ==========================================
// 3. 历史记录
// ==========================================
function renderHistory() {
    const list = $('historyList');
    list.innerHTML = '';

    const pet = AppState.getCurrentPet();
    if (!pet || !pet.history || pet.history.length === 0) {
        list.innerHTML = '<p class="history-empty">还没有互动记录</p>';
        return;
    }

    const history = [...pet.history].reverse();
    history.forEach(h => {
        const item = document.createElement('div');
        item.className = 'history-item';
        const statusInfo = STATUS_MAP[h.status] || STATUS_MAP.happy;
        item.innerHTML = `
            <span class="h-time">${formatTime(h.time)}</span>
            <div class="h-content">
                <div class="h-status">${statusInfo.emoji} ${statusInfo.label}</div>
                <div class="h-thought">${h.thought}</div>
            </div>
        `;
        list.appendChild(item);
    });
}

// ==========================================
// 4. 识别详情渲染
// ==========================================
function renderIdentifyDetails(preliminary) {
    if (!preliminary) return;

    const isUncertain = preliminary.plant_name === '无法确定' ||
                        (preliminary.plant_name && preliminary.plant_name.includes('推测'));
    const confidence = preliminary.confidence || 0;

    $('idResultPhoto').src = AppState.currentImage || '';
    $('idPlantName').textContent = preliminary.plant_name || '未知植物';
    $('idPlantDesc').textContent = preliminary.plant_profile || '暂无描述';

    const confPct = Math.round((confidence || 0.7) * 100);
    $('idConfFill').style.width = confPct + '%';
    $('idConfValue').textContent = confPct + '%';

    const observed = preliminary.observed_features || [];
    const obsEl = $('idObservedFeatures');
    const obsSec = $('idObservedSection');
    if (observed.length > 0) {
        obsEl.innerHTML = observed.map(f => `<li>${f}</li>`).join('');
        obsSec.classList.remove('hidden');
    } else {
        obsSec.classList.add('hidden');
    }

    const candidates = preliminary.likely_candidates || [];
    const candEl = $('idLikelyCandidates');
    const candSec = $('idCandidatesSection');
    if (candidates.length > 1 || (candidates.length === 1 && candidates[0].similarity < 0.8)) {
        candEl.innerHTML = candidates.map(c => `
            <div class="candidate-item">
                <span class="candidate-name">${c.name}</span>
                <span class="candidate-sim">${Math.round((c.similarity || 0) * 100)}%</span>
                <span class="candidate-reason">${c.reason || ''}</span>
            </div>
        `).join('');
        candSec.classList.remove('hidden');
    } else {
        candSec.classList.add('hidden');
    }

    const uncBox = $('idUncertaintyBox');
    const uncReason = preliminary.uncertainty_reason || '';
    if (uncReason && (isUncertain || confidence < 0.6)) {
        $('idUncertaintyReason').textContent = uncReason;
        uncBox.classList.remove('hidden');
    } else {
        uncBox.classList.add('hidden');
    }

    const suggestions = preliminary.improvement_suggestions || [];
    const sugEl = $('idImprovementSuggestions');
    const sugSec = $('idSuggestionsSection');
    if (suggestions.length > 0) {
        sugEl.innerHTML = suggestions.map(s => `
            <div class="suggestion-item">
                <span class="suggestion-issue">${s.issue || '建议'}</span>
                <span class="suggestion-text">${s.suggestion || ''}</span>
            </div>
        `).join('');
        sugSec.classList.remove('hidden');
    } else {
        sugSec.classList.add('hidden');
    }

    $('idExtraSection').classList.remove('hidden');
}

// ==========================================
// 5. 宠物选择渲染
// ==========================================
function renderPetSelection() {
    const grid = $('petGrid');
    grid.innerHTML = '';

    let presets = [...PET_PRESETS];
    const matchedPetId = AppState.identifyResult ? AppState.identifyResult.matchPet : null;
    if (matchedPetId) {
        presets.sort((a, b) => {
            if (a.id === matchedPetId) return -1;
            if (b.id === matchedPetId) return 1;
            return 0;
        });
    }

    presets.forEach((pet, idx) => {
        const isRecommended = matchedPetId && pet.id === matchedPetId;
        const card = document.createElement('div');
        card.className = 'pet-card' + (isRecommended ? ' selected' : '');
        card.dataset.petId = pet.id;
        card.innerHTML = `
            ${isRecommended ? '<span class="rec-badge">⭐ 最匹配</span>' : ''}
            <img src="${pet.image}" alt="${pet.name}">
            <p class="pet-card-name">${pet.name}</p>
            <p class="pet-card-desc">${pet.desc}</p>
        `;
        card.addEventListener('click', () => {
            grid.querySelectorAll('.pet-card').forEach(c => c.classList.remove('selected'));
            card.classList.add('selected');
            AppState.selectedPet = pet;
            setTimeout(() => {
                $('setupPetImage').src = pet.image;
                $('setupTypeName').textContent = pet.name;
                AppState.closeOverlay('selectPetOverlay');
                AppState.openOverlay('setupOverlay');
            }, 350);
        });
        grid.appendChild(card);

        if (isRecommended && idx === 0) {
            AppState.selectedPet = pet;
        }
    });
}

// ==========================================
// 6. 分析结果渲染
// ==========================================
async function renderResult(data) {
    const statusKey = data.status || 'happy';
    const statusInfo = STATUS_MAP[statusKey] || STATUS_MAP.happy;
    const d = AppState.getCurrentPet();
    if (!d) return;

    const now = new Date().toISOString();
    d.lastStatus = statusKey;
    d.lastThought = data.thought;
    d.lastAdvice = data.advice;
    d.lastPhoto = null;
    if (data.plantProfile) {
        d.plantProfile = data.plantProfile;
        d.plantName = data.plantProfile.plantName || d.plantName;
    }
    d.history.push({
        time: now,
        status: statusKey,
        thought: data.thought,
        advice: data.advice,
        image: null
    });
    if (d.history.length > 30) {
        d.history = d.history.slice(-30);
    }
    savePetData(AppState.petsData);

    // 同步诊断结果到后端历史记忆
    if (d.id) {
        try {
            const severityMap = {
                'happy':   '健康',
                'thirsty': '轻微',
                'sick':    '中等',
                'sleep':   '轻微',
                'dying':   '危重',
            };
            const severity = severityMap[statusKey] || '轻微';

            const recordBody = {
                plant_name: d.plantName,
                pet_name: d.petName,
                personality: d.personality,
                diagnosis: {
                    severity: severity,
                    status: statusKey,
                    petStatus: statusKey,
                    diagnosis: data.advice || '状态检查',
                    symptoms: [],
                    causes: [],
                    confidence: 0.8,
                    plantProfile: d.plantProfile || null
                },
                persona: {
                    mood: statusInfo.label,
                    monologue: data.thought,
                    catchphrase: '',
                    treatment: {}
                }
            };

            const resp = await fetch(`/api/pet/${d.id}/record`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(recordBody)
            });
            if (resp.ok) {
                console.log('[Record API] 诊断记录已保存');
            } else {
                console.warn('[Record API] 保存失败:', resp.status);
            }
        } catch (e) {
            console.warn('[Record API] 异常:', e);
        }
    }

    $('resultPetImage').src = resolvePetImage(d, statusKey);
    $('resultThought').textContent = data.thought;
    $('adviceText').textContent = data.advice;

    syncToDesktopPet();

    const tag = $('resultStatusTag');
    tag.textContent = statusInfo.emoji + ' ' + statusInfo.label;
    tag.className = 'diagnosis-status-tag ' + statusKey;
}

// ==========================================
// 7. 桌面宠物状态同步
// ==========================================
async function syncToDesktopPet() {
    const pet = AppState.getCurrentPet();
    if (!pet) return;
    const hasCustomAssetPack = pet.assetPack && pet.assetPack.manifestUrl;
    try {
        await fetch('/api/state', {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                petData: {
                    petId: hasCustomAssetPack ? pet.id : (pet.presetId || pet.id),
                    petUuid: pet.petUuid || pet.id,
                    fallbackPetId: pet.fallbackPetId || pet.presetId || 'greenie',
                    petName: pet.petName,
                    personality: pet.personality,
                    petType: pet.petType || '',
                    plantName: pet.plantName || '',
                    plantProfile: pet.plantProfile || null,
                    assetPack: pet.assetPack || null,
                    lastStatus: pet.lastStatus || 'happy',
                    lastThought: pet.lastThought || '',
                    ...(pet.lastWateredAt ? { lastWateredAt: pet.lastWateredAt } : {}),
                    ...(pet.lastFertilizedAt ? { lastFertilizedAt: pet.lastFertilizedAt } : {}),
                    ...(pet.lastRepottedAt ? { lastRepottedAt: pet.lastRepottedAt } : {}),
                    ...(pet.lastInteractedAt ? { lastInteractedAt: pet.lastInteractedAt } : {}),
                    ...(pet.careMemory ? { careMemory: pet.careMemory } : {}),
                    petImage: resolvePetImage(pet, pet.lastStatus || 'happy'),
                    history: pet.history || []
                }
            })
        });
    } catch (e) {
        console.warn('[DesktopPet] sync failed:', e);
    }
}

// ==========================================
// 8. 重置
// ==========================================
function doReset() {
    clearPetData();
    AppState.petsData = { version: 2, currentPetId: null, pets: [] };
    AppState.currentPetId = null;
    AppState.selectedPet = null;
    AppState.diagnosisResult = null;
    AppState.currentImage = null;
    AppState.currentImageFile = null;
    resetFileInputs();
    $('petNameInput').value = '';
    $('personalitySelect').value = '';
    $('btnConfirmSetup').disabled = true;
    renderGarden();
    showToast('庭院已重置');
}

// ==========================================
// 9. 粒子系统
// ==========================================
let particleCtx = null;
let particleAnimationId = null;
let particlesEnabled = true;
const particles = [];
const PARTICLE_COUNT = 30;

function initParticles() {
    const canvas = $('particleCanvas');
    if (!canvas) return;
    const settings = loadSettings();
    particlesEnabled = settings.particles !== false;
    if (!particlesEnabled) return;

    particleCtx = canvas.getContext('2d');
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);
    animateParticles();
}

function resizeCanvas() {
    const canvas = $('particleCanvas');
    if (!canvas) return;
    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;
}

function toggleParticles(enabled) {
    particlesEnabled = enabled;
    if (enabled && !particleAnimationId) {
        animateParticles();
    } else if (!enabled && particleAnimationId) {
        cancelAnimationFrame(particleAnimationId);
        particleAnimationId = null;
        if (particleCtx) particleCtx.clearRect(0, 0, particleCtx.canvas.width, particleCtx.canvas.height);
    }
}

function initParticleArray() {
    particles.length = 0;
    for (let i = 0; i < PARTICLE_COUNT; i++) {
        particles.push({
            x: Math.random() * window.innerWidth,
            y: Math.random() * window.innerHeight,
            size: Math.random() * 3 + 1,
            speedX: (Math.random() - 0.5) * 0.3,
            speedY: Math.random() * 0.3 + 0.1,
            opacity: Math.random() * 0.5 + 0.2,
            sway: Math.random() * Math.PI * 2,
            swaySpeed: Math.random() * 0.02 + 0.01,
        });
    }
}

function animateParticles() {
    if (!particlesEnabled || !particleCtx) return;

    if (particles.length === 0) initParticleArray();

    const ctx = particleCtx;
    const w = ctx.canvas.width;
    const h = ctx.canvas.height;

    ctx.clearRect(0, 0, w, h);

    particles.forEach(p => {
        p.sway += p.swaySpeed;
        p.x += p.speedX + Math.sin(p.sway) * 0.2;
        p.y += p.speedY;

        if (p.y > h) {
            p.y = -10;
            p.x = Math.random() * w;
        }
        if (p.x < -10) p.x = w + 10;
        if (p.x > w + 10) p.x = -10;

        ctx.beginPath();
        ctx.arc(p.x, p.y, p.size, 0, Math.PI * 2);
        ctx.fillStyle = `rgba(200, 230, 200, ${p.opacity})`;
        ctx.fill();
    });

    particleAnimationId = requestAnimationFrame(animateParticles);
}

// ==========================================
// 10. 引导提示
// ==========================================
function checkOnboarding() {
    const data = AppState.petsData;
    const hasPets = data && data.pets && data.pets.length > 0;
    const seen = localStorage.getItem('plant_garden_onboarding');
    if (!hasPets && !seen) {
        showOnboarding();
    }
}

function showOnboarding() {
    const tip = $('onboardingTip');
    if (tip) tip.classList.remove('hidden');
}

function hideOnboarding() {
    const tip = $('onboardingTip');
    if (tip) tip.classList.add('hidden');
    localStorage.setItem('plant_garden_onboarding', 'true');
}


// ==========================================
// 11. 追问界面渲染
// ==========================================
function renderQuestions(questions) {
    const body = $('questioningBody');
    body.innerHTML = '';
    AppState.currentAnswers = {};

    questions.forEach((q, idx) => {
        const block = document.createElement('div');
        block.className = 'question-block';

        const title = document.createElement('h3');
        title.textContent = `${idx + 1}. ${q.question}`;
        block.appendChild(title);

        const optionsDiv = document.createElement('div');
        optionsDiv.className = 'question-options';

        (q.options || []).forEach(opt => {
            const optionEl = document.createElement('label');
            optionEl.className = 'question-option';
            optionEl.dataset.questionId = q.id;
            optionEl.dataset.value = opt.value;

            const radio = document.createElement('input');
            radio.type = 'radio';
            radio.name = `q_${q.id}`;
            radio.value = opt.value;

            const textDiv = document.createElement('div');
            const labelSpan = document.createElement('span');
            labelSpan.className = 'option-label';
            labelSpan.textContent = opt.label;
            textDiv.appendChild(labelSpan);

            if (opt.hint) {
                const hintSpan = document.createElement('span');
                hintSpan.className = 'option-hint';
                hintSpan.textContent = opt.hint;
                textDiv.appendChild(hintSpan);
            }

            optionEl.appendChild(radio);
            optionEl.appendChild(textDiv);

            optionEl.addEventListener('click', () => {
                // 清除同组其他选中状态
                optionsDiv.querySelectorAll('.question-option').forEach(el => {
                    el.classList.remove('selected');
                    el.querySelector('input').checked = false;
                });
                optionEl.classList.add('selected');
                radio.checked = true;
                AppState.currentAnswers[q.id] = opt.value;
                checkAllQuestionsAnswered();
            });

            optionsDiv.appendChild(optionEl);
        });

        block.appendChild(optionsDiv);
        body.appendChild(block);
    });

    $('btnSubmitAnswers').disabled = true;
}

function checkAllQuestionsAnswered() {
    const allAnswered = AppState.currentQuestions.every(q =>
        AppState.currentAnswers[q.id] !== undefined
    );
    $('btnSubmitAnswers').disabled = !allAnswered;
}
