# PlantWhisper（植物在说）

> 拍一张植物照片，让植物以拟人化口吻说出自己的问题，并给出可执行的治疗方案。

## 项目简介

- **项目代号**: PlantWhisper
- **赛道**: 赛道四（视觉搜索）+ 赛道二（内容重构）
- **核心创意**: 视觉 + 语音 + 情感化交互的多模态植物医生

## 快速启动

```bash
# 1. 进入项目目录
cd plant_doctor

# 2. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置环境变量（复制.env模板并修改）
cp .env.example .env

# 5. 启动应用
python app.py

# 6. 访问
# 本机: http://localhost:5000
# 手机同局域网: http://你的IP:5000
```

## 环境变量配置

```bash
# 大模型配置（OpenAI兼容格式）
export LLM_BASE_URL="https://ark.cn-beijing.volces.com/api/v3"
export LLM_API_KEY="your-api-key"
export LLM_MODEL="your-vision-endpoint-id"
export TEXT_MODEL="your-text-endpoint-id"

# TTS配置
export USE_EDGE_TTS="false"
export TTS_BASE_URL="https://openspeech.bytedance.com/api/v1/tts"
export TTS_API_KEY="your-tts-key"

# 应用配置
export FLASK_ENV="development"
export MOCK_MODE="false"  # 设为true启用离线兜底
```

## 项目结构

```
plant_doctor/
├── README.md              # 项目说明、快速启动指南
├── requirements.txt       # Python依赖
├── config.py              # 统一配置管理
├── app.py                 # Flask主应用 + API路由
├── agents/                # Agent模块目录
│   ├── __init__.py
│   ├── llm_client.py      # 统一LLM调用封装（Agent C新增）
│   ├── vision_agent.py    # 视觉诊断（Agent C实现）
│   ├── question_agent.py  # 动态追问生成（Agent C实现）
│   ├── refine_agent.py    # 融合诊断（Agent C实现）
│   ├── persona_agent.py   # 拟人化文案（Agent C实现）
│   ├── tts_agent.py       # 语音合成（Agent C实现）
│   └── prompts/           # Prompt模板
│       ├── vision_system.md
│       ├── question_system.md
│       ├── refine_system.md
│       └── persona_system.md
├── static/                # 静态资源
│   ├── css/style.css      # 前端样式
│   ├── js/app.js          # 前端逻辑
│   ├── uploads/           # 上传图片
│   └── audio/             # 生成的语音
├── templates/
│   └── index.html         # 前端主页面
├── mock_data/             # Mock数据（开发测试用）
│   ├── __init__.py
│   ├── healthy.py         # 健康状态
│   ├── mild.py            # 轻微问题
│   ├── moderate.py        # 中等问题
│   ├── severe.py          # 严重问题
│   └── critical.py        # 危重状态
└── docs/                  # 项目文档
    ├── pitch_deck.md      # Pitch Deck内容
    ├── qna.md             # 答辩Q&A
    └── demo_script.md     # 视频拍摄脚本
```

## API接口规范

### POST /api/analyze
上传图片，返回初步诊断 + 追问

**Request**: multipart/form-data  
**Response**:
```json
{
  "preliminary": {
    "plant_name": "绿萝",
    "plant_name_en": "Epipremnum aureum",
    "symptoms": ["叶片发黄"],
    "severity": "中等",
    "diagnosis": "浇水过多导致根部缺氧",
    "causes": ["浇水频率过高", "排水不良"],
    "confidence": 0.82
  },
  "need_questions": true,
  "questions": [...],
  "session_id": "uuid"
}
```

### POST /api/diagnose
提交回答，返回完整诊断结果

**Request**: application/json  
**Response**:
```json
{
  "success": true,
  "image_url": "/static/uploads/xxx.jpg",
  "diagnosis": {...},
  "persona": {
    "mood": "委屈",
    "monologue": "主人，我最近有点渴...",
    "catchphrase": "拯救绿萝，从少浇水开始"
  },
  "treatment": {
    "urgency_level": "今天",
    "steps": [...],
    "recovery_time": "2-3周",
    "prevention": [...]
  },
  "audio_url": "/static/audio/xxx.mp3"
}
```

### GET /api/health
健康检查

### GET /api/mock/<severity>
获取Mock数据（severity: healthy|mild|moderate|severe|critical）

## 开发分工

| Agent | 职责 | 状态 |
|-------|------|------|
| Agent 0 | 项目脚手架搭建 | 已完成 |
| Agent A | Prompt工程与LLM调优 | 待开发 |
| Agent B | 前端交互与UI | 待开发 |
| Agent C | 后端与多模态集成 | **已完成** |
| Agent D | Demo内容制作 | 待开发 |

## 关键设计决策

1. **MOCK_MODE**: 一键切换离线兜底，确保黑客松现场演示不中断
2. **Session内存存储**: 简单dict，30分钟过期，黑客松场景够用
3. **OpenAI兼容格式**: 方便切换不同模型供应商
4. **Edge-TTS保底**: 网络不稳定时自动降级

## 注意事项

- **Agent C 已完成**：所有Agent模块已接入真实LLM/TTS，含多层兜底机制
- Mock数据完整可用，支持前端独立开发和离线演示
- 环境变量未配置时自动使用 Agent 内部规则兜底，确保演示不中断
- 新增 `/api/config` 接口供前端获取运行模式
- 详见 `AgentC_工作日志.md`
