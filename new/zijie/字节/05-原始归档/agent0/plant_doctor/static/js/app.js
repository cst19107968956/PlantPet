/**
 * PlantWhisper - 前端主逻辑
 * Agent B 版本 - 完善前端交互与UI
 *
 * 状态机:
 * STATE_IDLE -> STATE_PREVIEW -> STATE_ANALYZING -> STATE_QUESTIONING -> STATE_DIAGNOSING -> STATE_RESULT
 */

// ==========================================
// 配置
// ==========================================
const CONFIG = {
    API_BASE: '',
    MOCK_MODE: true,
    MOCK_SEVERITY: 'moderate',
    FACTS: [
        '你知道吗？绿萝其实是藤本植物',
        '多肉植物的叶子肥厚是为了储水',
        '向日葵的花盘其实是由很多小花组成的',
        '植物也会"睡觉"，这叫感夜运动',
        '世界上最高的树是红杉，可达115米',
        '碰碰香一摸就香，是因为叶片破损释放精油',
        '绿萝可以净化空气中的甲醛',
        '仙人掌的刺其实是变态的叶子',
        '香蕉树其实不是树，是巨型草本植物',
    ]
};

// 图片质量检测阈值
const QUALITY_THRESHOLDS = {
    minBrightness: 35,      // 平均亮度最低值 (0-255)
    maxBrightness: 245,     // 平均亮度最高值
    minGreenRatio: 0.08,    // 绿色像素最小占比
};

// ==========================================
// 状态管理
// ==========================================
const AppState = {
    currentScreen: 'screenIdle',
    sessionId: null,
    currentImage: null,
    currentImageFile: null,
    preliminary: null,
    questions: [],
    answers: {},
    diagnosisResult: null,
    audioPlaying: false,
    audioElement: null,
    qualityReport: null,

    goTo(screenId) {
        document.querySelectorAll('.screen').forEach(s => s.classList.add('hidden'));
        const target = document.getElementById(screenId);
        if (target) {
            target.classList.remove('hidden');
            this.currentScreen = screenId;
            window.scrollTo({ top: 0, behavior: 'smooth' });
        }
    }
};

// ==========================================
// DOM 元素缓存
// ==========================================
const $ = id => document.getElementById(id);

// ==========================================
// 初始化
// ==========================================
document.addEventListener('DOMContentLoaded', () => {
    bindEvents();
    updateStatus('准备就绪', 'ok');
    console.log('🌿 PlantWhisper initialized. Mock mode:', CONFIG.MOCK_MODE);
});

// ==========================================
// 事件绑定
// ==========================================
function bindEvents() {
    // 拍照/上传
    $('cameraInput').addEventListener('change', handleImageSelect);
    $('uploadInput').addEventListener('change', handleImageSelect);

    // 预览页
    $('btnBackPreview').addEventListener('click', () => AppState.goTo('screenIdle'));
    $('btnRetake').addEventListener('click', () => {
        resetFileInputs();
        AppState.goTo('screenIdle');
    });
    $('btnAnalyze').addEventListener('click', startAnalyze);

    // 追问页
    $('btnBackQuestion').addEventListener('click', () => AppState.goTo('screenPreview'));
    $('btnSubmitAnswers').addEventListener('click', submitAnswers);

    // 结果页
    $('btnBackResult').addEventListener('click', resetApp);
    $('btnNewDiagnosis').addEventListener('click', resetApp);
    $('voiceBtn').addEventListener('click', toggleAudio);
    $('btnShare').addEventListener('click', showShareCard);
    $('btnCloseShare').addEventListener('click', () => $('shareOverlay').classList.add('hidden'));

    // 点击遮罩关闭分享
    $('shareOverlay').addEventListener('click', (e) => {
        if (e.target === $('shareOverlay')) $('shareOverlay').classList.add('hidden');
    });

    // 质量提示弹窗
    const btnIgnore = $('btnQualityIgnore');
    const btnRetake = $('btnQualityRetake');
    const qualityOverlay = $('qualityOverlay');
    if (btnIgnore) {
        btnIgnore.addEventListener('click', () => {
            qualityOverlay.classList.add('hidden');
        });
    }
    if (btnRetake) {
        btnRetake.addEventListener('click', () => {
            qualityOverlay.classList.add('hidden');
            resetFileInputs();
            AppState.goTo('screenIdle');
        });
    }
    if (qualityOverlay) {
        qualityOverlay.addEventListener('click', (e) => {
            if (e.target === qualityOverlay) qualityOverlay.classList.add('hidden');
        });
    }
}

// ==========================================
// 图片处理与质量检测
// ==========================================
function handleImageSelect(e) {
    const file = e.target.files[0];
    if (!file) return;

    // 基础检查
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

        // 图片质量预检
        checkImageQuality(dataUrl).then(report => {
            AppState.qualityReport = report;
            AppState.goTo('screenPreview');

            // 更新拍照提示
            updatePhotoTip(report);

            // 如果质量不达标，显示提示
            if (!report.passed) {
                showQualityWarning(report);
            }
        });
    };
    reader.readAsDataURL(file);
}

/**
 * 图片质量检测
 * 检测：平均亮度、绿色像素占比（植物占比粗略估计）
 */
function checkImageQuality(dataUrl) {
    return new Promise((resolve) => {
        const img = new Image();
        img.onload = () => {
            const canvas = document.createElement('canvas');
            const ctx = canvas.getContext('2d');
            // 缩小采样以提高性能
            const maxDim = 256;
            const scale = Math.min(1, maxDim / Math.max(img.width, img.height));
            canvas.width = Math.floor(img.width * scale);
            canvas.height = Math.floor(img.height * scale);
            ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

            const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
            const data = imageData.data;
            const totalPixels = data.length / 4;

            let totalBrightness = 0;
            let greenPixels = 0;

            for (let i = 0; i < data.length; i += 4) {
                const r = data[i];
                const g = data[i + 1];
                const b = data[i + 2];

                // 亮度 (ITU-R BT.601)
                const brightness = 0.299 * r + 0.587 * g + 0.114 * b;
                totalBrightness += brightness;

                // 绿色像素判断：绿色分量显著高于红和蓝
                if (g > r + 15 && g > b + 15 && g > 40) {
                    greenPixels++;
                }
            }

            const avgBrightness = totalBrightness / totalPixels;
            const greenRatio = greenPixels / totalPixels;

            const issues = [];
            if (avgBrightness < QUALITY_THRESHOLDS.minBrightness) {
                issues.push('画面过暗，建议在光线充足处拍摄');
            }
            if (avgBrightness > QUALITY_THRESHOLDS.maxBrightness) {
                issues.push('画面过亮，可能细节丢失');
            }
            if (greenRatio < QUALITY_THRESHOLDS.minGreenRatio) {
                issues.push('未检测到足够的绿色植物，请让植物占画面主要位置');
            }

            resolve({
                avgBrightness: Math.round(avgBrightness),
                greenRatio: Math.round(greenRatio * 100),
                passed: issues.length === 0,
                issues: issues
            });
        };
        img.onerror = () => {
            resolve({ passed: true, issues: [], avgBrightness: 128, greenRatio: 50 });
        };
        img.src = dataUrl;
    });
}

function updatePhotoTip(report) {
    const tipEl = $('photoTip');
    if (!tipEl) return;
    if (!report.passed) {
        tipEl.innerHTML = '<span class="tip-icon">⚠️</span><span>检测建议：' + report.issues[0] + '</span>';
        tipEl.style.background = 'linear-gradient(transparent, rgba(200,40,40,0.7))';
    } else {
        tipEl.innerHTML = '<span class="tip-icon">✓</span><span>照片质量良好，可以开始分析</span>';
        tipEl.style.background = 'linear-gradient(transparent, rgba(46,125,50,0.7))';
    }
}

function showQualityWarning(report) {
    const title = $('qualityTitle');
    const issues = $('qualityIssues');
    const overlay = $('qualityOverlay');
    if (title) title.textContent = '照片质量提示';
    if (issues) issues.innerHTML = report.issues.map(issue => '<li>' + issue + '</li>').join('');
    if (overlay) overlay.classList.remove('hidden');
}

function resetFileInputs() {
    $('cameraInput').value = '';
    $('uploadInput').value = '';
}

// ==========================================
// 分析流程
// ==========================================
async function startAnalyze() {
    AppState.goTo('screenAnalyzing');
    updateStatus('正在分析...', 'loading');
    startFactCarousel();
    animateProgress();

    try {
        let result;

        if (CONFIG.MOCK_MODE) {
            await delay(2000);
            const resp = await fetch('/api/mock/' + CONFIG.MOCK_SEVERITY);
            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            const data = await resp.json();
            result = data.analyze;
        } else {
            const formData = new FormData();
            const blob = await fetch(AppState.currentImage).then(r => r.blob());
            formData.append('image', blob, AppState.currentImageFile ? AppState.currentImageFile.name : 'plant.jpg');

            const resp = await fetch('/api/analyze', {
                method: 'POST',
                body: formData
            });

            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            result = await resp.json();
        }

        AppState.sessionId = result.session_id;
        AppState.preliminary = result.preliminary;
        AppState.questions = result.questions || [];

        if (result.need_questions && result.questions && result.questions.length > 0) {
            renderQuestions(result.questions);
            AppState.goTo('screenQuestioning');
            updateStatus('等待回答', 'ok');
        } else {
            await doDiagnose({});
        }

    } catch (err) {
        console.error('Analyze error:', err);
        updateStatus('分析失败', 'error');
        showToast('分析出错了，请重试或检查网络连接');
        AppState.goTo('screenPreview');
    }
}

// ==========================================
// 追问渲染与交互
// ==========================================
function renderQuestions(questions) {
    const container = $('questionsList');
    container.innerHTML = '';
    AppState.answers = {};

    questions.forEach((q, idx) => {
        const card = document.createElement('div');
        card.className = 'question-card';
        let optionsHtml = '';
        q.options.forEach(opt => {
            optionsHtml += '<div class="option-item" data-value="' + opt.value + '" role="button" tabindex="0">' +
                '<div class="option-radio"></div>' +
                '<div class="option-content">' +
                '<span class="option-label">' + opt.label + '</span>' +
                (opt.hint ? '<span class="option-hint">' + opt.hint + '</span>' : '') +
                '</div></div>';
        });
        card.innerHTML = '<p class="question-text">' + (idx + 1) + '. ' + q.question + '</p>' +
            '<div class="options-list" data-qid="' + q.id + '">' + optionsHtml + '</div>';
        container.appendChild(card);
    });

    // 绑定选项点击和键盘事件
    container.querySelectorAll('.option-item').forEach(item => {
        const selectHandler = () => {
            const list = item.closest('.options-list');
            const qid = list.dataset.qid;
            const value = item.dataset.value;

            list.querySelectorAll('.option-item').forEach(opt => {
                opt.classList.remove('selected');
                opt.setAttribute('aria-checked', 'false');
            });
            item.classList.add('selected');
            item.setAttribute('aria-checked', 'true');

            AppState.answers[qid] = value;
            checkAllAnswered();
        };

        item.addEventListener('click', selectHandler);
        item.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                selectHandler();
            }
        });
    });

    $('btnSubmitAnswers').disabled = true;
}

function checkAllAnswered() {
    const answeredCount = Object.keys(AppState.answers).length;
    const totalCount = AppState.questions.length;
    const btn = $('btnSubmitAnswers');
    btn.disabled = answeredCount < totalCount;
    btn.textContent = '提交回答，查看诊断（' + answeredCount + '/' + totalCount + '）';
}

async function submitAnswers() {
    AppState.goTo('screenDiagnosing');
    updateStatus('正在诊断...', 'loading');
    await doDiagnose(AppState.answers);
}

// ==========================================
// 诊断结果获取
// ==========================================
async function doDiagnose(answers) {
    try {
        let result;

        if (CONFIG.MOCK_MODE) {
            await delay(1500);
            const resp = await fetch('/api/mock/' + CONFIG.MOCK_SEVERITY);
            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            const data = await resp.json();
            result = data.diagnose;
        } else {
            const resp = await fetch('/api/diagnose', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    session_id: AppState.sessionId,
                    answers: answers
                })
            });

            if (!resp.ok) throw new Error('HTTP ' + resp.status);
            result = await resp.json();
        }

        AppState.diagnosisResult = result;
        renderResult(result);
        AppState.goTo('screenResult');
        updateStatus('诊断完成', 'ok');

    } catch (err) {
        console.error('Diagnose error:', err);
        updateStatus('诊断失败', 'error');
        showToast('诊断出错了，请重试');
        AppState.goTo('screenQuestioning');
    }
}

// ==========================================
// 结果渲染
// ==========================================
function renderResult(data) {
    const diag = data.diagnosis || {};
    const persona = data.persona || {};
    const treatment = data.treatment || {};

    // 植物名片
    $('resultPhoto').src = data.image_url || AppState.currentImage || '';
    $('plantName').textContent = diag.plant_name || '未知植物';
    $('plantNameEn').textContent = diag.plant_name_en || '';

    const severity = diag.severity || '未知';
    const badge = $('severityBadge');
    badge.textContent = severity;
    badge.className = 'severity-badge ' + severityClass(severity);

    // 情绪色 - 根据严重程度给自白卡片加边框色
    const monoCard = $('monologueCard');
    monoCard.className = 'monologue-card mood-' + (severityClass(severity) || 'mild');

    // 自白
    $('monologueText').textContent = persona.monologue || '主人，我不太舒服...';
    $('catchphrase').textContent = persona.catchphrase || '';

    // 治疗方案
    const urgency = treatment.urgency_level || '今天';
    const urgencyTag = $('urgencyTag');
    urgencyTag.textContent = '紧急程度：' + urgency;
    urgencyTag.className = 'urgency-tag urgency-' + (urgency === '立即' ? 'now' : urgency === '今天' ? 'today' : 'week');

    // 步骤
    const stepsList = $('stepsList');
    stepsList.innerHTML = '';
    (treatment.steps || []).forEach((step, idx) => {
        const div = document.createElement('div');
        div.className = 'step-item';
        div.innerHTML =
            '<span class="step-num">' + (idx + 1) + '</span>' +
            '<div class="step-content">' +
            '<p class="step-action">' + step.action + '</p>' +
            '<p class="step-reason">' + step.reason + '</p>' +
            '<div class="step-meta">' +
            '<span class="step-frequency">' + step.frequency + '</span>' +
            (step.alternative ? '<span class="step-alternative">替代: ' + step.alternative + '</span>' : '') +
            '<span class="step-feasibility ' + feasibilityClass(step.feasibility) + '">' + step.feasibility + '</span>' +
            '</div></div>';
        stepsList.appendChild(div);
    });

    $('recoveryTime').textContent = treatment.recovery_time || '待定';

    // 预防措施
    const prevList = $('preventionList');
    prevList.innerHTML = '';
    (treatment.prevention || []).forEach(p => {
        const li = document.createElement('li');
        li.textContent = p;
        prevList.appendChild(li);
    });

    // 分享卡片预填充
    $('sharePhoto').src = data.image_url || AppState.currentImage || '';
    $('shareMonologue').textContent = persona.monologue || '';
    $('shareCatchphrase').textContent = persona.catchphrase || '';

    // 预加载音频
    preloadAudio(data.audio_url);
}

// ==========================================
// 语音播放（支持真实音频 + Web Speech API保底）
// ==========================================
function preloadAudio(audioUrl) {
    if (!audioUrl) return;
    AppState.audioElement = new Audio(audioUrl);
    AppState.audioElement.preload = 'auto';
}

function toggleAudio() {
    const waveform = $('waveform');
    const btnLabel = $('voiceBtn').querySelector('.voice-label');

    // 如果有真实音频URL且已加载
    if (AppState.audioElement && AppState.diagnosisResult && AppState.diagnosisResult.audio_url) {
        if (AppState.audioPlaying) {
            AppState.audioElement.pause();
            AppState.audioPlaying = false;
            waveform.classList.add('hidden');
            btnLabel.textContent = '听听它怎么说';
        } else {
            AppState.audioElement.currentTime = 0;
            AppState.audioElement.play().then(() => {
                AppState.audioPlaying = true;
                waveform.classList.remove('hidden');
                btnLabel.textContent = '播放中...';
            }).catch(err => {
                console.error('Audio play failed:', err);
                speakWithWebSpeech();
            });

            AppState.audioElement.onended = () => {
                AppState.audioPlaying = false;
                waveform.classList.add('hidden');
                btnLabel.textContent = '听听它怎么说';
            };

            AppState.audioElement.onerror = () => {
                console.error('Audio error');
                speakWithWebSpeech();
            };
        }
        return;
    }

    // 没有音频URL时，使用Web Speech API保底
    speakWithWebSpeech();
}

/**
 * Web Speech API 保底方案
 */
function speakWithWebSpeech() {
    const waveform = $('waveform');
    const btnLabel = $('voiceBtn').querySelector('.voice-label');
    const text = (AppState.diagnosisResult && AppState.diagnosisResult.persona)
        ? AppState.diagnosisResult.persona.monologue
        : '主人，我不太舒服...';

    if (!('speechSynthesis' in window)) {
        showToast('您的浏览器不支持语音播放');
        return;
    }

    if (AppState.audioPlaying) {
        window.speechSynthesis.cancel();
        AppState.audioPlaying = false;
        waveform.classList.add('hidden');
        btnLabel.textContent = '听听它怎么说';
    } else {
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = 'zh-CN';
        utterance.rate = 0.95;
        utterance.pitch = 1.05;

        // 尝试选择中文女声
        const voices = window.speechSynthesis.getVoices();
        const zhVoice = voices.find(v => v.lang.includes('zh') && v.name.includes('女'))
            || voices.find(v => v.lang.includes('zh'))
            || voices[0];
        if (zhVoice) utterance.voice = zhVoice;

        utterance.onstart = () => {
            AppState.audioPlaying = true;
            waveform.classList.remove('hidden');
            btnLabel.textContent = '播放中...';
        };

        utterance.onend = () => {
            AppState.audioPlaying = false;
            waveform.classList.add('hidden');
            btnLabel.textContent = '听听它怎么说';
        };

        utterance.onerror = () => {
            AppState.audioPlaying = false;
            waveform.classList.add('hidden');
            btnLabel.textContent = '听听它怎么说';
            showToast('语音播放失败，请重试');
        };

        window.speechSynthesis.speak(utterance);
    }
}

// 预加载语音列表（某些浏览器需要）
if ('speechSynthesis' in window) {
    window.speechSynthesis.getVoices();
    window.speechSynthesis.onvoiceschanged = () => {
        window.speechSynthesis.getVoices();
    };
}

// ==========================================
// 分享卡片
// ==========================================
function showShareCard() {
    $('shareOverlay').classList.remove('hidden');

    // 尝试使用原生分享API（移动端）
    if (navigator.share && AppState.diagnosisResult) {
        const persona = AppState.diagnosisResult.persona || {};
        navigator.share({
            title: '植物在说 - 我的植物诊断结果',
            text: (persona.catchphrase || '来看看我的植物说了什么'),
            url: window.location.href
        }).catch(() => {
            // 用户取消或分享失败，保持遮罩显示
        });
    }
}

// ==========================================
// 重置应用
// ==========================================
function resetApp() {
    // 停止音频
    if (AppState.audioElement) {
        AppState.audioElement.pause();
        AppState.audioElement = null;
    }
    if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel();
    }

    AppState.sessionId = null;
    AppState.currentImage = null;
    AppState.currentImageFile = null;
    AppState.preliminary = null;
    AppState.questions = [];
    AppState.answers = {};
    AppState.diagnosisResult = null;
    AppState.audioPlaying = false;
    AppState.qualityReport = null;

    resetFileInputs();
    $('previewImage').src = '';
    $('waveform').classList.add('hidden');
    $('voiceBtn').querySelector('.voice-label').textContent = '听听它怎么说';

    // 重置拍照提示
    const tipEl = $('photoTip');
    if (tipEl) {
        tipEl.innerHTML = '<span class="tip-icon">💡</span><span>建议在自然光下拍摄，让植物占画面主要位置</span>';
        tipEl.style.background = 'linear-gradient(transparent, rgba(0,0,0,0.6))';
    }

    AppState.goTo('screenIdle');
    updateStatus('准备就绪', 'ok');
}

// ==========================================
// UI 辅助函数
// ==========================================
function updateStatus(text, type) {
    $('statusText').textContent = text;
    const dot = $('statusDot');
    dot.className = 'status-dot';
    if (type === 'loading') dot.classList.add('loading');
    if (type === 'error') dot.classList.add('error');
}

function severityClass(severity) {
    const map = {
        '健康': 'healthy',
        '轻微': 'mild',
        '中等': 'moderate',
        '严重': 'severe',
        '危重': 'critical'
    };
    return map[severity] || '';
}

function feasibilityClass(f) {
    if (f === '立即能做') return 'easy';
    if (f === '需要准备') return 'prepare';
    return 'buy';
}

function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

function startFactCarousel() {
    const el = $('factCarousel');
    let idx = Math.floor(Math.random() * CONFIG.FACTS.length);
    el.textContent = CONFIG.FACTS[idx];

    const interval = setInterval(() => {
        if (AppState.currentScreen !== 'screenAnalyzing') {
            clearInterval(interval);
            return;
        }
        idx = (idx + 1) % CONFIG.FACTS.length;
        el.textContent = CONFIG.FACTS[idx];
    }, 2500);
}

function animateProgress() {
    const fill = $('progressFill');
    fill.style.width = '0%';
    let p = 0;

    const interval = setInterval(() => {
        if (AppState.currentScreen !== 'screenAnalyzing') {
            clearInterval(interval);
            fill.style.width = '100%';
            return;
        }
        p += Math.random() * 10;
        if (p > 92) p = 92;
        fill.style.width = p + '%';
    }, 300);
}

/**
 * 轻量Toast提示
 */
function showToast(message) {
    let toast = $('toastMessage');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'toastMessage';
        toast.style.cssText = 'position:fixed;bottom:80px;left:50%;transform:translateX(-50%) translateY(20px);background:rgba(0,0,0,0.75);color:white;padding:12px 24px;border-radius:24px;font-size:14px;z-index:200;opacity:0;transition:all 0.3s ease;pointer-events:none;max-width:80%;text-align:center;';
        document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.style.opacity = '1';
    toast.style.transform = 'translateX(-50%) translateY(0)';

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(-50%) translateY(20px)';
    }, 2500);
}

// ==========================================
// 快捷调试（开发时可在控制台使用）
// ==========================================
window.PlantWhisper = {
    state: AppState,
    config: CONFIG,
    setMockSeverity(s) { CONFIG.MOCK_SEVERITY = s; console.log('Mock severity set to:', s); },
    toggleMock() { CONFIG.MOCK_MODE = !CONFIG.MOCK_MODE; console.log('Mock mode:', CONFIG.MOCK_MODE); },
    skipToResult() {
        // 快速跳转到结果页（用于UI调试）
        fetch('/api/mock/' + CONFIG.MOCK_SEVERITY)
            .then(r => r.json())
            .then(data => {
                AppState.diagnosisResult = data.diagnose;
                renderResult(data.diagnose);
                AppState.goTo('screenResult');
            });
    }
};
