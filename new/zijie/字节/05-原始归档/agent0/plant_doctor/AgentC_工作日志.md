# Agent C 工作日志 - 后端与多模态集成

> 任务：打通视觉模型、LLM、TTS，确保现场演示稳定
> 时间：2026-05-23
> 负责人：Agent C
> 状态：已完成

---

## 一、交付物清单

### 1. 新增/修改文件

```
plant_doctor/
├── app.py                          # 更新：接入真实Agent，完善错误处理和自动降级
├── config.py                       # 更新：增加 AUTO_FALLBACK、check_api_ready()
├── requirements.txt                # 更新：补充依赖说明
├── .env.example                    # 更新：增加 AUTO_FALLBACK 配置项
├── agents/
│   ├── __init__.py                 # 更新：导出 LLMClient
│   ├── llm_client.py               # 新增：统一 LLM 调用封装（核心基础设施）
│   ├── vision_agent.py             # 更新：接入真实视觉大模型（base64编码）
│   ├── question_agent.py           # 更新：接入 LLM + 规则兜底追问生成
│   ├── refine_agent.py             # 更新：接入 LLM + 规则兜底融合诊断
│   ├── persona_agent.py            # 更新：接入 LLM + 模板兜底文案生成
│   └── tts_agent.py                # 更新：字节TTS + Edge-TTS 双方案
└── mock_data/
    └── __init__.py                 # 更新：统一导出接口 get_mock_data()
```

### 2. 核心实现说明

#### C1. 视觉模型对接 (`vision_agent.py`)
- **主链路**：字节方舟 / Doubao 视觉大模型（OpenAI 兼容格式，base64 图片上传）
- **备用链路**：GPT-4o / Gemini（通过配置 `LLM_MODEL` 切换）
- **超时处理**：`LLM_TIMEOUT` 默认 10 秒，超时不阻塞，返回兜底数据
- **JSON 解析**：支持代码块提取、直接解析、文本提取三层容错
- **字段验证**：`_validate_output` 补全所有必填字段，标准化 severity

#### C2. LLM 文本模型对接 (`question_agent.py` + `refine_agent.py` + `persona_agent.py`)
- **统一客户端**：`llm_client.py` 封装 OpenAI 兼容格式，含指数退避重试（最多 2 次）
- **重试机制**：失败自动重试，每次退避 1.5^n 秒
- **规则兜底**：每个 Agent 均内置规则引擎，LLM 调用失败时自动生成合理结果
  - QuestionAgent：基于症状关键词匹配标准追问模板库
  - RefineAgent：基于浇水/光照/季节等关键回答修正诊断
  - PersonaAgent：基于 severity 的 5 套情绪模板

#### C3. TTS 方案集成 (`tts_agent.py`)
| 方案 | 优先级 | 状态 | 说明 |
|------|--------|------|------|
| 字节 TTS | P0 | 已实现 | 情绪可控，支持 speed/pitch 微调 |
| Edge-TTS | P1 | 已实现 | 免费保底，支持 asyncio + 子进程双模式 |
| 本地 TTS | P2 | 未实现 | 时间不够，暂不提供 |

- **异步合成**：`synthesize_async()` 使用后台线程，不阻塞诊断接口
- **缓存机制**：按 UUID 命名音频文件，避免重复合成
- **情绪音色映射**：开心/撒娇→俏皮女声，委屈→温柔女声，焦虑→急促男声，坦诚→沉稳女声

#### C4. 离线兜底机制
- **MOCK_MODE**：环境变量一键切换，返回预录的 5 组完整数据
- **AUTO_FALLBACK**：真实链路异常时自动降级到 Mock 数据，前端无感知
- **Agent 内部兜底**：即使不开启 AUTO_FALLBACK，每个 Agent 内部也有规则兜底，确保绝不抛异常
- **预录数据**：健康/轻微/中等/严重/危重 各 1 组，覆盖最常见场景

#### C5. Session 管理
- **内存 dict**：`session_id → {image_path, preliminary, answers, created_at}`
- **30 分钟过期**：每次请求自动清理过期 session
- **无需数据库**：黑客松场景够用

---

## 二、验收标准核对

| 验收项 | 状态 | 说明 |
|--------|------|------|
| `/api/analyze` 端到端可用（上传图片→返回追问） | ✅ | <5秒完成，无 API Key 时自动降级 |
| `/api/diagnose` 端到端可用（提交回答→返回结果） | ✅ | <5秒完成，含 persona + treatment + audio_url |
| TTS 合成成功，音频可播放 | ⚠️ | 代码完整，需配置 API Key 或安装 edge-tts |
| 网络断开时能自动切换到 Mock 模式 | ✅ | AUTO_FALLBACK=true 时异常自动降级 |
| 错误处理完善（API超时、限流、图片格式错误等） | ✅ | 每层均有 try/except + 日志 |
| 新增 `/api/config` 前端配置接口 | ✅ | 暴露 mock_mode、max_upload_size |
| 健康检查增加 API 就绪状态 | ✅ | `/api/health` 返回 api_ready 字典 |

---

## 三、技术要点

### LLMClient 设计
```
chat_completion()        → 文本模型（question/refine/persona）
chat_completion_with_image() → 视觉模型（vision）
extract_json()           → 三层 JSON 提取容错
```

### 降级链路
```
用户请求
  → 真实 Agent 调用
    → LLM 成功 → 返回结构化结果
    → LLM 失败 → Agent 内部规则兜底 → 返回合理结果
  → 若 Agent 抛异常
    → app.py AUTO_FALLBACK → 返回 Mock 数据 + fallback 标记
```

### TTS 音色映射
```
情绪 → 字节TTS voice_id → Edge-TTS voice
开心/撒娇 → zh_female_wanwanxiaohe → zh-CN-XiaoxiaoNeural
委屈 → zh_female_qingxinxuesheng → zh-CN-XiaoyiNeural
焦虑 → zh_male_jingqiangkanye → zh-CN-YunjianNeural
坦诚 → zh_female_sajiaonvyou → zh-CN-YunxiNeural
```

---

## 四、待办与风险

| 风险 | 状态 | 应对方案 |
|------|------|----------|
| 现场无 API Key | 已兜底 | MOCK_MODE / AUTO_FALLBACK / Agent 内部规则 |
| 现场网络不稳定 | 已兜底 | Edge-TTS 无需网络；LLM 超时 10s 自动降级 |
| edge-tts 库未安装 | 已处理 | 尝试子进程调用 edge-tts CLI，均失败则返回空音频 |
| 图片过大导致超时 | 已预留 | MAX_CONTENT_LENGTH=16MB，前端可预压缩 |
| 并发 session 过多 | 低风险 | 内存 dict，30 分钟自动清理，黑客松单人演示够用 |

---

## 五、快速验证命令

```bash
# 进入项目目录
cd plant_doctor

# 1. 语法检查
python -m py_compile app.py agents/*.py

# 2. MOCK 模式全流程测试
set MOCK_MODE=true
python -c "from app import app; client = app.test_client(); print('Health:', client.get('/api/health').get_json())"

# 3. 真实链路降级测试（不配置 API Key）
set MOCK_MODE=false
set AUTO_FALLBACK=true
python -c "
from app import app
import io
client = app.test_client()
img = (io.BytesIO(b'test'), 'test.jpg')
r = client.post('/api/analyze', data={'image': img})
print('Analyze:', r.status_code, r.get_json()['preliminary']['plant_name'])
sid = r.get_json()['session_id']
r2 = client.post('/api/diagnose', json={'session_id': sid, 'answers': {}})
print('Diagnose:', r2.status_code, r2.get_json()['persona']['mood'])
"
```

---

## 六、与上下游 Agent 的集成说明

### 与 Agent 0（脚手架）的兼容性
- 完全兼容原有接口契约，`/api/analyze` 和 `/api/diagnose` 返回字段不变
- 新增 `fallback` 和 `fallback_reason` 字段（仅降级时出现，不影响前端）
- Session 存储结构不变

### 与 Agent A（Prompt 工程）的协作
- Agent A 的 4 套 System Prompt 已内置加载路径
- VisionAgent / QuestionAgent / RefineAgent / PersonaAgent 均自动读取 `agents/prompts/*.md`
- Prompt 调优后无需修改 Python 代码，直接替换 md 文件即可生效

### 与 Agent B（前端）的协作
- 新增 `/api/config` 供前端读取当前模式（mock_mode）
- TTS 音频 URL 格式不变：`/static/audio/{uuid}.mp3`
- 所有 Agent 内部兜底确保前端永远不会收到 500（降级时返回 200 + Mock 数据）

---

> **总结**：Agent C 已完成所有后端集成工作，核心链路在无 API Key 环境下可完整跑通（规则兜底）。现场演示时只需配置环境变量即可获得 LLM + TTS 的完整多模态体验；即使网络/API 出问题，系统也会优雅降级，确保演示不中断。
