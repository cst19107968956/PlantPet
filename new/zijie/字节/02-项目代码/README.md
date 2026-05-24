# PlantPet（植物侦探）

> 拍一张植物照片，让植物以拟人化口吻说出自己的问题，并给出可执行的治疗方案。

## 赛道选择

**赛道四（视觉搜索 + 大模型）+ 赛道二（内容重构）**

## 一句话价值

将冰冷的植物病虫害识别，转化为有温度、可执行、可持续陪伴的AI植物医生。

---

## 核心创新（对应评分维度）

### 1. 选题立意与价值（15%）

- **真实痛点**：城市人群养植物死亡率高（约70%），核心原因是"看不懂植物信号"
- **差异化**：不是冷冰冰的百科查询，而是"植物在说话"——拟人化诊断降低认知门槛
- **双场景覆盖**：Web端诊断 + Desktop桌宠陪伴，从"治病"延伸到"日常陪伴"

### 2. AI技术与产品创新（30%）

**五阶段Agent链路：**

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
┌─────────────────┐
│  PersonaAgent   │
│ 拟人化文案       │
└─────────────────┘
```

**技术亮点：**
- 多模型切换：GPT-4o / Qwen / Doubao 一键切换，适配不同场景
- 图片压缩：3MB → 100-300KB，自动修正EXIF旋转
- 三层兜底：Agent规则 → AUTO_FALLBACK → MOCK_MODE，确保演示稳定
- ChatMemory：跨会话历史记忆，"好久不见"的问候感

### 3. 交互体验与完成度（20%）

- **治愈系庭院UI**：纯CSS绘制田园场景，精灵动画、粒子效果、时间主题切换
- **追问流程**：视觉诊断后动态生成追问，提升诊断准确率
- **状态机管理**：完整的前端状态流转（领养→识别→追问→诊断→陪伴）
- **Desktop桌宠**：PySide6悬浮窗，离线状态漂移，SSE实时同步

### 4. 用户价值与效果（20%）

- **输出可执行**：不只是"浇水过多"，而是"停止浇水3-5天，倾斜花盆倒掉积水"
- **情绪陪伴**：5种性格 × 8种状态 = 丰富的心声表达
- **历史追踪**：localStorage持久化，查看植物状态变化趋势

### 5. 技术深度与扩展潜力（15%）

- **扩展路径**：App化（React Native）→ IoT传感器接入（土壤湿度/光照）→ 社区分享
- **Prompt工程**：4套独立System Prompt文件化，可迭代调优
- **架构解耦**：Agent链路清晰，可独立替换/升级任意环节

---

## 快速启动

```bash
cd src/web

# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置环境变量
copy .env.example .env
# 编辑 .env，填写 LLM API Key

# 3. 启动
python app.py

# 4. 访问 http://localhost:5010
```

**Mock模式（无需API Key）：**
```bash
set MOCK_MODE=true
python app.py
```

---

## 项目结构

```
02-项目代码/
├── src/
│   ├── web/                    # Flask Web应用
│   │   ├── app.py              # 主应用 + API路由
│   │   ├── config.py           # 统一配置（多模型切换）
│   │   ├── agents/             # Agent模块
│   │   │   ├── vision_agent.py     # 视觉诊断
│   │   │   ├── question_agent.py   # 追问生成
│   │   │   ├── refine_agent.py     # 融合诊断
│   │   │   ├── persona_agent.py    # 拟人化文案
│   │   │   └── llm_client.py       # LLM统一封装
│   │   ├── static/
│   │   │   ├── js/             # 前端模块化
│   │   │   │   ├── data.js     # 静态数据
│   │   │   │   ├── utils.js    # 工具函数
│   │   │   │   ├── state.js    # 状态管理
│   │   │   │   ├── ui.js       # UI渲染
│   │   │   │   └── app.js      # 业务逻辑
│   │   │   └── css/style.css   # 样式
│   │   └── templates/index.html
│   └── desktop/                # PySide6桌宠
│       ├── main.py
│       └── app/
├── assets/                     # 提交物
│   ├── pitch_deck.html
│   └── poster.html
└── README.md                   # 本文件
```

---

## API接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/analyze` | POST | 上传图片，返回初步诊断 + 追问 |
| `/api/diagnose` | POST | 提交回答，返回完整诊断 |
| `/api/pet/{id}/visit` | POST | 记录访问，返回历史记忆 |
| `/api/pet/{id}/chat` | POST | 与精灵自由对话 |
| `/api/pet/{id}/record` | POST | 记录诊断历史 |
| `/api/health` | GET | 健康检查 |

---

## 团队分工（25小时黑客松）

| Agent | 职责 | 交付物 |
|-------|------|--------|
| Agent 0 | 脚手架搭建 | Flask框架、前端骨架、Mock数据 |
| Agent A | Prompt工程 | 4套System Prompt、测试脚本 |
| Agent B | 前端UI/UX | 庭院场景、状态机、精灵动画 |
| Agent C | 后端集成 | 真实LLM接入、多模型切换、兜底机制 |
| Agent D | Demo制作 | Pitch Deck、演示视频、答辩Q&A |

---

## 关键技术决策

1. **Flask + 纯前端SPA**：轻量、快速迭代、单文件部署
2. **OpenAI兼容格式**：统一封装，切换模型零成本
3. **localStorage持久化**：黑客松场景够用，无需数据库
4. **Edge-TTS保底**：网络不稳定时自动降级（已移除TTS，专注文字交互）
5. **追问机制**：视觉诊断 + 用户问答融合，提升准确率
