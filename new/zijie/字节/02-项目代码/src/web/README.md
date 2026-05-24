# PlantPet（植物在说 / 植物侦探）

> 拍一张植物照片，让植物以拟人化口吻说出自己的问题，并给出可执行的治疗方案。

## 项目简介

- **项目代号**: PlantPet / 植物侦探
- **赛道**: 赛道四（视觉搜索）+ 赛道二（内容重构）
- **核心创意**: 视觉 + 语音 + 情感化交互的多模态植物医生
- **开发周期**: 25小时黑客松
- **团队分工**: Agent 0（脚手架）→ Agent A（Prompt工程）→ Agent B（前端UI）→ Agent C（后端集成）→ Agent D（Demo制作）

## 快速启动

```bash
# 1. 进入项目目录
cd web_backend

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量（复制.env模板并修改）
cp .env.example .env    # Windows: copy .env.example .env

# 5. 启动应用
python app.py

# 6. 访问
# 本机: http://localhost:5010
# 手机同局域网: http://你的IP:5010
```

## 环境变量配置

```bash
# ==========================================
# 大模型配置（OpenAI兼容格式）
# ==========================================

# --- 模型切换开关（vision / text 可独立设置）---
# 选项: gpt4o | qwen | doubao
VISION_PROVIDER=qwen
TEXT_PROVIDER=qwen

# --- 通用中转站配置（适用于统一代理平台）---
LLM_BASE_URL=https://your-proxy.com/v1
LLM_API_KEY=your-generic-key
LLM_MODEL=qwen-vl-plus       # 视觉/多模态模型通用回退
TEXT_MODEL=qwen-plus         # 文本模型通用回退

# --- 方案 A：GPT-4o（OpenAI 官方 / 中转代理）---
GPT4O_BASE_URL=https://api.openai.com/v1
GPT4O_API_KEY=your-openai-key
GPT4O_VISION_MODEL=gpt-4o
GPT4O_TEXT_MODEL=gpt-4o-mini

# --- 方案 B：通义千问 Qwen（推荐国内中转站）---
QWEN_BASE_URL=
QWEN_API_KEY=
QWEN_VISION_MODEL=qwen-vl-plus
QWEN_TEXT_MODEL=qwen-plus

# --- 方案 C：豆包 Doubao（字节火山 Ark）---
DOUBAO_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
DOUBAO_API_KEY=your-ark-api-key
DOUBAO_VISION_MODEL=your-vision-endpoint-id
DOUBAO_TEXT_MODEL=your-text-endpoint-id

# --- 视觉模型兼容性微调 ---
VISION_DETAIL=high          # 设为 high/low/auto，某些中转站报错则留空
GEMINI_MERGE_SYSTEM_PROMPT=false  # Gemini/Qwen中转站不支持system role时设为true

# 请求超时
LLM_TIMEOUT=30
LLM_MAX_RETRIES=2

# ==========================================
# TTS配置
# ==========================================
USE_EDGE_TTS=true           # true=使用免费Edge-TTS，false=使用字节TTS
TTS_BASE_URL=https://openspeech.bytedance.com/api/v1/tts
TTS_API_KEY=your-tts-key
TTS_VOICE_ID=zh_female_wanwanxiaohe_moon_bigtts

# ==========================================
# 应用运行配置
# ==========================================
MOCK_MODE=false             # true=所有接口返回预录Mock数据
AUTO_FALLBACK=true          # LLM失败时自动降级到Mock数据兜底
SECRET_KEY=plantpet-dev-key-change-in-production
```

## 项目结构

```
web_backend/
├── README.md                  # 项目说明、快速启动指南（本文件）
├── requirements.txt           # Python依赖
├── .env.example               # 环境变量模板
├── config.py                  # 统一配置管理（支持多模型切换）
├── app.py                     # Flask主应用 + API路由
├── start.bat                  # Windows快速启动脚本
├── test_gemini_vision.py      # Gemini视觉模型测试脚本
├── test_vision_switch.py      # 多模型切换测试脚本
├── agents/                    # Agent模块目录
│   ├── __init__.py
│   ├── llm_client.py          # 统一LLM调用封装（核心基础设施）
│   ├── vision_agent.py        # 视觉诊断（图片压缩 + base64编码 + 多模型支持）
│   ├── question_agent.py      # 动态追问生成（LLM + 规则兜底）
│   ├── refine_agent.py        # 融合诊断（LLM + 规则兜底）
│   ├── persona_agent.py       # 拟人化文案 + 治疗方案（LLM + 模板兜底）
│   ├── tts_agent.py           # 语音合成（字节TTS + Edge-TTS双保险）
│   └── prompts/               # System Prompt模板（Agent A调优成果）
│       ├── vision_system.md
│       ├── question_system.md
│       ├── refine_system.md
│       └── persona_system.md
├── static/                    # 静态资源
│   ├── css/style.css          # 前端样式（移动端优先）
│   ├── js/app.js              # 前端主逻辑（状态机 + localStorage）
│   ├── images/pets/           # 宠物精灵图片
│   ├── uploads/               # 上传图片存储
│   └── audio/                 # 生成的语音文件
├── templates/
│   └── index.html             # 前端主页面（单页应用）
└── mock_data/                 # Mock数据（5种严重程度，开发测试用）
    ├── __init__.py
    ├── healthy.py             # 健康状态
    ├── mild.py                # 轻微问题
    ├── moderate.py            # 中等问题
    ├── severe.py              # 严重问题
    └── critical.py            # 危重状态
```

## 核心架构

### 后端 Agent 链路

```
用户上传图片
    │
    ▼
┌─────────────────┐     ┌─────────────────┐
│  VisionAgent    │────▶│ QuestionAgent   │
│  视觉诊断        │     │ 动态追问生成     │
└─────────────────┘     └─────────────────┘
    │                          │
    │  preliminary             │  questions
    ▼                          ▼
┌─────────────────┐     ┌─────────────────┐
│  RefineAgent    │◀────│  用户回答        │
│ 融合诊断         │     │ answers         │
└─────────────────┘     └─────────────────┘
    │
    ▼
┌─────────────────┐     ┌─────────────────┐
│  PersonaAgent   │────▶│   TTSAgent      │
│ 拟人化文案       │     │  语音合成        │
└─────────────────┘     └─────────────────┘
```

**三层兜底机制：**
1. **Agent 内部兜底**: 每个 Agent 均有规则引擎，LLM 调用失败时自动生成合理结果
2. **AUTO_FALLBACK**: 真实链路异常时，app.py 自动降级到 Mock 数据
3. **MOCK_MODE**: 一键切换离线兜底，确保演示不中断

### 前端状态机

```
screenWelcome ──拍照/上传──▶ screenPreview ──开始调查──▶ screenIdentify
                                                              │
                                                              ▼
screenGarden ◀──确认── screenSelectPet ◀──生成完成── screenGenerating
    │
    ▼
screenHome ──拍照/上传──▶ screenPreview ──分析植物状态──▶ screenAnalyzing
                                                             │
                                                             ▼
                                                      screenResult ──继续陪伴──▶ screenHome
```

### 多模型切换支持

| Provider | 视觉模型 | 文本模型 | 适用场景 |
|----------|----------|----------|----------|
| **qwen** (默认) | qwen-vl-plus | qwen-plus | 国内中转站，免费额度 |
| **doubao** | doubao-vision-pro-32k | doubao-lite-32k | 字节火山，速度快价格低 |
| **gpt4o** | gpt-4o | gpt-4o-mini | OpenAI官方/中转，通用能力强 |

切换方式：修改 `.env` 中的 `VISION_PROVIDER` 和 `TEXT_PROVIDER`

## API接口规范

### POST /api/analyze
上传图片，返回初步诊断 + 追问

**Request**: `multipart/form-data`
- `image`: 图片文件（jpg/png/webp，最大16MB）

**Response**:
```json
{
  "preliminary": {
    "plant_name": "绿萝",
    "plant_name_en": "Epipremnum aureum",
    "plant_profile": "天南星科藤本植物，叶片心形翠绿...",
    "symptoms": ["叶片发黄"],
    "severity": "中等",
    "diagnosis": "浇水过多导致根部缺氧",
    "causes": ["浇水频率过高", "排水不良"],
    "confidence": 0.82,
    "seasonal_context": "否",
    "growth_stage": "生长期",
    "observed_features": ["叶片呈心形", "叶脉羽状明显"],
    "likely_candidates": [
      {"name": "绿萝", "similarity": 0.82, "reason": "心形叶+羽状脉"}
    ],
    "uncertainty_reason": "",
    "improvement_suggestions": []
  },
  "need_questions": true,
  "questions": [
    {
      "id": "q1",
      "type": "single_choice",
      "question": "黄叶主要出现在哪些叶片？",
      "options": [
        {"value": "new_leaf", "label": "新叶发黄", "hint": "可能缺微量元素"},
        {"value": "old_leaf", "label": "老叶发黄", "hint": "可能自然老化或缺氮"}
      ]
    }
  ],
  "session_id": "uuid"
}
```

### POST /api/diagnose
提交回答，返回完整诊断结果

**Request**: `application/json`
```json
{
  "session_id": "uuid",
  "answers": {"q1": "old_leaf", "q2": "every2-3"}
}
```

**Response**:
```json
{
  "success": true,
  "image_url": "/static/uploads/xxx.jpg",
  "diagnosis": {
    "plant_name": "绿萝",
    "symptoms": ["叶片发黄"],
    "severity": "中等",
    "diagnosis": "浇水过多导致根部缺氧",
    "causes": ["浇水频率过高", "排水不良"],
    "confidence": 0.85,
    "evidence": {"visual": [...], "qa": [...]},
    "recommendations": ["减少浇水频率", "检查排水孔"]
  },
  "persona": {
    "mood": "委屈",
    "monologue": "主人...我感觉不太舒服，叶子有点黄...",
    "catchphrase": "少浇一点，爱我多一点"
  },
  "treatment": {
    "urgency_level": "今天",
    "steps": [
      {
        "action": "停止浇水3-5天",
        "reason": "让土壤充分干燥",
        "frequency": "一次性",
        "alternative": "如果土壤很湿，可移至通风处",
        "feasibility": "立即能做"
      }
    ],
    "recovery_time": "2-3周",
    "prevention": ["遵循见干见湿原则", "定期检查排水"]
  },
  "audio_url": "/static/audio/xxx.mp3",
  "fallback": false,
  "fallback_reason": ""
}
```

### GET /api/health
健康检查

**Response**:
```json
{
  "status": "ok",
  "timestamp": "2026-05-23T10:00:00",
  "mock_mode": false,
  "api_ready": {
    "vision": true,
    "text": true,
    "tts_bytedance": false,
    "tts_edge": true
  }
}
```

### GET /api/config
获取前端可用配置

**Response**:
```json
{
  "mock_mode": false,
  "max_upload_size": 16777216
}
```

### GET /api/mock/<severity>
获取Mock数据（severity: healthy|mild|moderate|severe|critical）

## 开发分工与状态

| Agent | 职责 | 状态 | 交付物 |
|-------|------|------|--------|
| Agent 0 | 项目脚手架搭建 | ✅ 已完成 | Flask框架、前端骨架、Mock数据 |
| Agent A | Prompt工程与LLM调优 | ✅ 已完成 | 4套System Prompt、测试脚本 |
| Agent B | 前端交互与UI | ✅ 已完成 | 完整单页应用、图片质检、语音播放 |
| Agent C | 后端与多模态集成 | ✅ 已完成 | 真实LLM/TTS接入、多层兜底机制 |
| Agent D | Demo内容制作 | ✅ 已完成 | Pitch Deck、视频脚本、Q&A、海报 |

## 关键技术决策

1. **多模型切换**: 通过 `VISION_PROVIDER`/`TEXT_PROVIDER` 环境变量独立控制视觉/文本模型，支持 qwen/doubao/gpt4o 一键切换
2. **图片压缩优化**: VisionAgent 自动将图片等比缩略到 1024px、JPEG quality=85，修正 EXIF 旋转，降低传输时间和 Token 消耗
3. **MOCK_MODE**: 环境变量一键切换离线兜底，确保黑客松现场演示不中断
4. **AUTO_FALLBACK**: 真实链路异常时自动降级到 Mock 数据，前端无感知
5. **Session 内存存储**: 简单 dict，30 分钟过期，黑客松单人演示场景够用
6. **OpenAI 兼容格式**: 统一 LLMClient 封装，方便切换不同模型供应商
7. **Edge-TTS 保底**: 网络不稳定或 API Key 未配置时自动降级到免费 TTS
8. **文件自动清理**: 启动时清理超过 7 天/超过 100 个的上传图片和音频文件

## 故障排查指南

### 启动问题

**问题**: `ModuleNotFoundError: No module named 'flask'`
**解决**: `pip install -r requirements.txt`

**问题**: `ImportError: cannot import name 'Config' from 'config'`
**解决**: 确保在 `web_backend/` 目录内运行 `python app.py`，不要从上级目录运行

### LLM API 问题

**问题**: 401 Unauthorized
**解决**: 检查 `.env` 中的 `LLM_API_KEY` 是否正确，注意是否有多余空格

**问题**: 404 Not Found
**解决**: 检查 `LLM_BASE_URL` 是否以 `/v1` 结尾；检查模型名称/endpoint ID 是否正确

**问题**: 429 Too Many Requests
**解决**: 降低请求频率；检查是否有其他应用共用同一 API Key

**问题**: Gemini/Qwen 中转站报错 "system role is not supported"
**解决**: `.env` 中设置 `GEMINI_MERGE_SYSTEM_PROMPT=true`

**问题**: Qwen-VL 中转站报错包含 "detail" 字段
**解决**: `.env` 中设置 `VISION_DETAIL=`（留空）

**问题**: 收到 301/302 重定向
**解决**: 将 `LLM_BASE_URL` 改为 `https://` 协议

### TTS 问题

**问题**: 没有音频输出
**解决**: 
- 检查 `USE_EDGE_TTS=true` 可使用免费 Edge-TTS（需安装 `edge-tts`）
- 或配置 `TTS_API_KEY` 并设置 `USE_EDGE_TTS=false`
- 检查 `static/audio/` 目录是否存在且有写入权限

### 前端问题

**问题**: 移动端拍照按钮无响应
**解决**: 已修复——使用 `capture="environment"`，iOS/Safari 兼容性已优化

**问题**: 同名文件重复上传不触发
**解决**: 已修复——每次选择后重置 `input.value = ''`

### 降级调试

```bash
# 测试 MOCK 模式（不依赖任何 API）
set MOCK_MODE=true
python app.py

# 测试 AUTO_FALLBACK（不配置 API Key）
set MOCK_MODE=false
set AUTO_FALLBACK=true
python app.py
```

## 性能指标

| 指标 | 目标 | 实际 |
|------|------|------|
| /api/analyze 响应时间 | < 5s | ~3-5s（含图片上传） |
| /api/diagnose 响应时间 | < 5s | ~2-4s |
| 图片压缩后大小 | < 500KB | ~100-300KB |
| 前端首屏加载 | < 3s | ~1.5s |
| TTS 合成时间 | < 5s | Edge-TTS ~2-3s |

## 注意事项

- **Agent C 已完成**：所有 Agent 模块已接入真实 LLM/TTS，含多层兜底机制
- Mock 数据完整可用，支持前端独立开发和离线演示
- 环境变量未配置时自动使用 Agent 内部规则兜底，确保演示不中断
- 图片上传最大限制 16MB，超过会自动拒绝
- 所有 Agent 内部兜底确保前端永远不会收到 500（降级时返回 200 + Mock 数据）
- 生产环境部署时建议：
  - 修改 `SECRET_KEY`
  - 关闭 `debug=False`
  - 使用 HTTPS
  - 考虑将 Session 存储迁移到 Redis/SQLite

## 相关文档

- `../../docs/design/OPTIMIZATION_DESIGN.md` — 已知问题诊断与优化方案
- `../../../05-原始归档/agentC/工作日志.md` — Agent C 详细开发记录
- `../../docs/demo/pitch_deck.md` — Pitch Deck 内容
- `../../docs/demo/qna.md` — 答辩 Q&A
- `../../docs/demo/demo_script.md` — 视频拍摄脚本
