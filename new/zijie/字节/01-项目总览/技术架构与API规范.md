# 技术架构与API规范

> 配套文档：[产品方案与需求](产品方案与需求.md) · [植物娘生成方案](unique_pet_generation_plan.md)
>
> 这份文档面向团队成员，每个技术选择都附"为什么选这个方向"，方便接手和并行开发。

---

## 一、整体架构

```
                        [手机/电脑浏览器]
                              │
                              │  HTTP / SSE
                              ▼
                    ┌──────────────────────┐
                    │   Flask Web 服务      │
                    │   (localhost:5000)    │
                    │                       │
                    │  ┌─────────────────┐  │
                    │  │ 业务 API         │  │   /api/analyze
                    │  │  - 视觉诊断      │  │   /api/diagnose
                    │  │  - 拟人化文案    │  │   /api/pet/<id>/...
                    │  │  - 聊天（后置）  │  │
                    │  └─────────────────┘  │
                    │                       │
                    │  ┌─────────────────┐  │
                    │  │ desktop_api 蓝图 │  │   /api/state
                    │  │  - 状态存储      │  │   /api/state/events (SSE)
                    │  │  - 行为调度      │  │
                    │  │  - 事件广播      │  │
                    │  └─────────────────┘  │
                    └──────────┬────────────┘
                               │
                               │  本地文件
                               ▼
                ┌────────────────────────────┐
                │  %APPDATA%\PlantPet\        │   state.json
                │  data\chat_memories\        │   {pet_id}.json
                │  static\generated_pets\     │   {pet_uuid}/manifest.json
                │  static\uploads\            │   原始照片
                └────────────────────────────┘
                               ▲
                               │  SSE / HTTP poll
                               │
                    ┌──────────┴───────────┐
                    │   桌面端 (PyQt/Tk)    │
                    │   - 常驻小窗          │
                    │   - 按 state 切图     │
                    │   - 托盘菜单          │
                    └──────────────────────┘
```

**为什么是这个架构**：
Web 服务是唯一的真相源（视觉模型调用、状态计算、数据落盘都在这里），桌面端只是一个"显示终端"——它通过 SSE 订阅状态变化，按 manifest 切换图片，不做任何业务逻辑。这样桌面端崩了不影响数据，业务改动也不用频繁动桌面端代码。手机和电脑访问的是同一个 `localhost:5000`，前端一份代码两端通用。

---

## 二、目录结构（现状 + 演进）

```
src/
├── web/                          # Flask 服务端（核心）
│   ├── app.py                    # 主应用，业务 API 入口
│   ├── config.py                 # 配置管理（API Key、阈值、特性开关）
│   ├── settings.json             # 运行时配置（可在不重启时编辑）
│   ├── personality_presets.py    # 性格预设和默认推断
│   ├── chat_memory.py            # 每株植物的成长档案（聊天/诊断/访问历史）
│   │
│   ├── agents/                   # AI Agent 模块
│   │   ├── llm_client.py         # 统一 LLM 调用封装（含降级）
│   │   ├── vision_agent.py       # 视觉诊断：品种 + 健康 + 视觉特征
│   │   ├── question_agent.py     # 动态追问生成
│   │   ├── refine_agent.py       # 融合诊断：视觉 + 问答
│   │   ├── persona_agent.py      # 拟人化文案 + 治疗方案
│   │   ├── chat_agent.py         # 聊天对话（后置功能）
│   │   └── prompts/              # System Prompt 模板
│   │
│   ├── desktop_api/              # 桌面端专用蓝图（独立可拔插）
│   │   ├── __init__.py           # 路由：/api/state, /api/state/events
│   │   ├── state_store.py        # state.json 落盘读写
│   │   ├── sse_broker.py         # SSE 事件广播
│   │   └── behavior_scheduler.py # 时间漂移调度（idle → thirsty 等）
│   │
│   ├── data/
│   │   └── chat_memories/        # 每只 pet 一个 JSON
│   │
│   ├── static/
│   │   ├── images/pets/          # demo 角色 GIF 资产（绿萝、多肉）
│   │   ├── generated_pets/       # 异步生成的专属 pet 资产（含 manifest）
│   │   ├── uploads/              # 用户上传的原始照片
│   │   ├── js/, css/             # 前端
│   │   └── audio/                # TTS 缓存（后置）
│   │
│   ├── templates/index.html      # 单页 web（手机/电脑共用）
│   └── mock_data/                # 离线兜底诊断数据
│
└── desktop/                      # 桌面端（PyQt）
    ├── main.py                   # 程序入口
    ├── settings_loader.py
    └── app/
        ├── pet_window.py         # 常驻无边框小窗
        ├── presets.py            # pet_id + status → 图片路径解析
        ├── state_client.py       # 订阅 /api/state/events
        ├── tray.py               # 系统托盘菜单（暂停/显示/打开设置/退出）
        ├── flask_launcher.py     # 顺带拉起 Flask（单机部署便利）
        ├── behavior_timer.py     # 本地空闲计时
        ├── bubble.py             # 状态气泡（后置功能）
        ├── quick_chat_bubble.py  # 快速聊天气泡（后置）
        └── chat_dialog.py        # 聊天窗（后置）
```

**为什么 desktop_api 独立成 Blueprint**：
让"桌宠相关接口"和"业务诊断接口"在代码层面解耦——桌宠那块出 bug 不会污染诊断主流程，方便单独 revert 或合并。`init_desktop_api(app)` 一行挂载，删除也是一行。

**为什么 chat_memory 单独成文件**：
"每株植物的成长档案"是产品的核心资产（详见产品文档"长期沉淀"原则），不能跟某个 Agent 绑在一起。它需要被诊断流程、聊天流程、状态调度共同写入和读取。

**为什么桌面端和 web 端代码分两个目录**：
两端的依赖差异极大（PyQt vs Flask）、运行时长不同（桌面常驻 vs 请求驱动）、维护频率也不同。强行塞一起会让任何一端的依赖更新都波及对方。

---

## 三、技术选型（带选择理由）

### 后端：Python Flask

继续用 Flask，不切 FastAPI 也不切 Node。

**为什么**：现有代码已经在 Flask 上跑通了 desktop_api 蓝图、SSE 推送、行为调度。Demo 阶段的请求量根本压不到 Flask 性能上限，没有切换收益，切换成本反而是几天工作。

### 视觉模型：字节方舟（Doubao 视觉）为主，GPT-4o 为备

调用层抽象为 `llm_client.py`，业务代码不直接绑模型。

**为什么主选字节方舟**：比赛现场网络对字节自家服务最优，调用稳定性是 demo 现场的硬指标。同时这是字节比赛，用自家模型在表达上也更顺。备选 GPT-4o 是为了开发期断网调试。

### LLM 文案：字节方舟（Doubao 文本）

`vision_agent / question_agent / refine_agent / persona_agent / chat_agent` 全部走同一个 `LLMClient`。

**为什么**：和视觉模型同源，统一 API Key 管理、统一限流策略、统一错误处理。多家模型混用会让降级和成本估算都变复杂，demo 阶段不值。

### TTS：字节 TTS（默认关闭）+ Edge-TTS（兜底）

**注意**：TTS 在新方案里**降级为后置边缘功能**，不再是核心。

**为什么**：产品文档已经确立"桌面端零打扰、不主动发声"原则。TTS 现在只可能在 web 聊天窗里作为"点小喇叭朗读回复"的可选项，使用频次极低。所以保留代码框架但默认关闭，不再投入优化。

### 前端：原生 HTML5 + CSS + JS，单页应用

不上 React/Vue，不上构建工具链。

**为什么**：手机和电脑共用同一份代码，原生 H5 兼容性最稳。引入框架就要管打包、热更新、polyfill，demo 阶段是负担。当前 `templates/index.html + static/js/app.js` 的形态已经够用。

### 桌面端：PyQt（基于现有 `plant_pet_desktop` 实现）

**为什么**：现有代码已经在 PyQt 上跑通了无边框常驻窗、SSE 订阅、托盘菜单、GIF 状态切换。Electron 包体太大且渲染开销不必要——桌面 pet 本质上只是一个会变图的小窗。

### 状态存储：本地 JSON 文件（`state.json` + `chat_memories/`）

不引入 SQLite、不引入云端、不引入用户系统。

**为什么**：产品文档明确"Demo 阶段从简，不引入账号/云端"。当前的"每株植物一个 JSON 文件"结构对单用户场景完全够用，读写都是同步的，调试时直接打开文件看就行。日后真要加多用户/同步，再迁移到 SQLite 也只是改 `chat_memory.py` 一个文件。

### 部署：Flask 直接跑 + 桌面端可顺带拉起 Flask

**为什么**：用户安装桌面端后双击运行，`flask_launcher.py` 自动拉起本地 Flask 服务，对用户透明。不用单独装服务、不用配端口、不用开机自启。比赛 demo 现场也只需要一台机器就能演示完整链路。

---

## 四、关键数据流

### 流程 A：首次拍照创建专属 pet

```
手机/电脑浏览器
    │  ① 选择/拍摄照片 → POST /api/analyze (multipart)
    ▼
Flask
    │  ② VisionAgent 识别 → 返回品种 + 视觉特征 + 健康评估
    │  ③ QuestionAgent 生成追问（如品种置信度不够）
    │  ④ 创建 session_id 缓存中间结果
    ▼
浏览器展示追问
    │  ⑤ 用户回答 → POST /api/diagnose (json)
    ▼
Flask
    │  ⑥ RefineAgent 融合诊断 → PersonaAgent 拟人化文案
    │  ⑦ 异步触发 pet 生成（短期：从 demo 角色复制资产；长期：走 unique_pet_generation_plan）
    │  ⑧ ChatMemory.record_diagnosis 写入成长档案
    │  ⑨ desktop_api state_store 写入 petData → SSE 广播
    ▼
桌面端
    │  ⑩ 收到 SSE 事件 → 切换图片为新 pet 的 happy 状态
```

### 流程 B：日常状态漂移（无用户操作）

```
behavior_scheduler 后台线程（默认 N 分钟一次）
    │  ① 读取 state.json，对比 lastPhotoAt / lastWateredAt
    │  ② 命中漂移规则（如 "上次浇水 > X 天 → thirsty"）
    │  ③ 更新 lastStatus → state_store.patch
    ▼
state_store
    │  ④ 落盘 + 触发 listener → SSE 广播
    ▼
桌面端 → 切图
```

### 流程 C：用户打卡"我浇水了"（无照片）

```
浏览器 → POST /api/care/checkin {action: "watered"} (新增接口)
    │
Flask
    │  ① ChatMemory 写入护理记录
    │  ② state_store.patch({lastWateredAt: now, lastStatus: "happy"})
    ▼
SSE 广播 → 桌面端切图
```

### 流程 D：拍照后续诊断（已有 pet）

走流程 A 的 ⑤-⑩，但跳过 ⑦ 的 pet 生成步骤，只更新状态和成长档案。

---

## 五、API 接口规范

### 5.1 业务诊断接口（现状已实现）

#### `POST /api/analyze`
上传图片，返回初步诊断 + 追问。

- **Request**：`multipart/form-data` — `image` 文件，可选 `manual_plant_name`
- **Response**：`{preliminary, need_questions, questions, session_id}`
- **作用**：vision pipeline 的第一步，产出植物档案雏形

#### `POST /api/diagnose`
提交追问回答，返回完整诊断 + 拟人化文案。

- **Request**：`application/json` — `{session_id, answers}`
- **Response**：`{success, image_url, diagnosis, persona, treatment, audio_url?}`
- **作用**：vision + 问答融合的最终输出，写入成长档案

### 5.2 Pet 成长档案接口（现状已实现）

#### `POST /api/pet/<pet_id>/visit`
记录访问，返回距上次访问时长和历史摘要。

#### `GET /api/pet/<pet_id>/history`
取该 pet 的所有历史（默认 50 条）。

#### `POST /api/pet/<pet_id>/chat` *（后置功能，已有但 MVP 不主推）*
基于成长档案的角色扮演聊天。

#### `GET /api/pet/<pet_id>/info`
基础信息：名字、品种、性格、访问次数。

#### `POST /api/pet/<pet_id>/record`
前端将诊断结果回传后端，写入历史。

#### `DELETE /api/pet/<pet_id>/delete`
删除某 pet 的全部记录。

### 5.3 桌面端状态接口（现状已实现，desktop_api 蓝图）

#### `GET /api/state`
获取当前 petData。

#### `POST /api/state`
整体替换 petData。

#### `PATCH /api/state`
部分字段更新。**桌面端 / 业务流程切换状态时主要用这个。**

#### `DELETE /api/state`
重置 pet。

#### `GET /api/state/events`
**SSE 事件流**，桌面端长连接订阅，状态变化时立即推送。
- 心跳间隔：`SSE_KEEPALIVE_INTERVAL`（config 可调）
- 队列上限：`SSE_QUEUE_MAXSIZE`

### 5.4 待新增接口

#### `POST /api/care/checkin`（新增）
用户打卡"我浇水了/施肥了/换盆了"。

- **Request**：`{action: "watered" | "fertilized" | "repotted", note?: string}`
- **Response**：`{success, petData}`
- **为什么要新增**：产品文档把"打卡"列为一等公民，但现有接口只支持"拍照后写诊断结果"。需要一个不依赖照片就能更新状态的入口。

#### `POST /api/pets/generate`（新增，对应 unique_pet_generation_plan 阶段 2/3）
启动异步生成专属 pet 资产。

- **Request**：`{image_url, plantProfile, personality, style}`
- **Response**：`{job_id, fallbackPetId}` — 立即返回兜底 pet
- **为什么异步**：生成可能耗时几十秒到几分钟，不能阻塞诊断主流程。用户先用 fallback，生成完成后通过 SSE 无感替换。

#### `GET /api/pets/generate/<job_id>`（新增）
查询生成任务状态。

- **Response**：`{status: "queued"|"generating_base"|"generating_states"|"ready"|"failed"}`

#### `GET /api/pets/<pet_uuid>/manifest`（新增）
读取专属 pet 的资产清单。桌面端按 manifest 切图，不再依赖硬编码的 `PET_STATUS_IMAGES`。

### 5.5 辅助接口（现状已实现）

- `GET /api/health` — 健康检查（含 mock_mode 和 API 就绪状态）
- `GET /api/config` — 前端可见的配置（mock_mode、上传大小限制等）
- `GET /api/mock/<severity>` — 取离线兜底数据（healthy/mild/moderate/severe/critical）

---

## 六、数据持久化设计

### 6.1 petData（`state.json`）

桌面端实时显示用，单个 JSON，全量替换或字段更新。

```json
{
  "petId": "custom_pet_20260523_x7a2",
  "fallbackPetId": "greenie",
  "petName": "萝萝",
  "personality": "治愈",
  "plantProfile": {
    "plantName": "绿萝",
    "confidence": 0.86,
    "leafShape": "心形叶",
    "mainColor": "#6fbf4a",
    "potColor": "white",
    "visibleTraits": ["叶片偏大", "藤蔓垂落"]
  },
  "assetPack": {
    "status": "ready",
    "manifestUrl": "/static/generated_pets/pet_20260523_x7a2/manifest.json"
  },
  "careMemory": {
    "lastWateredAt": "2026-05-22T10:00:00Z",
    "lastPhotoAt": "2026-05-23T15:40:00Z",
    "streakDays": 1
  },
  "lastStatus": "happy",
  "lastMood": "开心",
  "lastThought": "今天叶子舒展开了。",
  "lastAdvice": "继续保持散射光。"
}
```

**为什么这个结构**：
- `petId + fallbackPetId` 双 id：自定义资产失败时还能回落到 demo 角色
- `plantProfile` 独立分组：让"植物本体信息"和"pet 化身信息"分离，未来同一株植物换皮也不丢档案
- `assetPack.manifestUrl` 不直接放图片字段：异步生成时 manifest 一次性发布全套图，桌面端按需读取，原子性更好
- `careMemory` 独立分组：行为调度器只关心这一块，不用解析整个对象

### 6.2 ChatMemory（`data/chat_memories/{pet_id}.json`）

每只 pet 一个文件，沉淀：访问记录、诊断历史、聊天历史、护理打卡。

**为什么按 pet_id 分文件**：单文件易于调试和手动检查；未来删除某只 pet 是删一个文件，不是从大表里查；多个 pet 之间不会互相阻塞读写。

### 6.3 资产文件（`static/generated_pets/{pet_uuid}/`）

```
static/generated_pets/{pet_uuid}/
  manifest.json     # 状态 → 图片路径映射
  base.png          # canonical base
  happy.gif
  thirsty.gif
  sick.gif
  sleep.gif
  dying.gif
```

**为什么 manifest 化**：让桌面端不需要理解生成逻辑，只读 manifest 就知道每个状态对应哪张图。生成失败时单个状态可以重做，不影响其他状态。

### 6.4 存储路径

| 数据 | 路径 | 为什么 |
|------|------|--------|
| `state.json` | `%APPDATA%\PlantPet\` | 跟随 OS 用户隔离，符合 Windows 应用习惯 |
| `chat_memories/*.json` | `src/web/data/chat_memories/` | 跟随 web 服务，方便调试时翻看 |
| `generated_pets/` | `src/web/static/generated_pets/` | 走 Flask 静态目录，URL 直接可访问 |
| `uploads/` | `src/web/static/uploads/` | 同上 |
| demo 角色资产 | `src/web/static/images/pets/` | 跟随源码，安装包一并打包 |

---

## 七、状态调度规则（behavior_scheduler）

实装的 5 个状态（详见产品文档"状态系统"章节）：

| 状态 | 触发条件 | 调度器是否主动驱动 |
|------|---------|-------------------|
| `happy` | 最近诊断为健康 / 默认 / 置信度不足回落 | ❌ 仅响应诊断结果 |
| `thirsty` | 距上次浇水/打卡超过阈值 | ✅ 漂移触发 |
| `sick` | 视觉诊断检出病症 | ❌ 仅响应诊断 |
| `sleep` | 用户长时间无任何互动 | ✅ 漂移触发 |
| `dying` | 视觉诊断检出危急 | ❌ 仅响应诊断 |

**为什么调度器只管 thirsty 和 sleep**：
其余状态都是"真相驱动"——由真实诊断决定，调度器不应该凭空猜测植物生病或濒死。thirsty 和 sleep 本质上是"时间衰减提醒"，没有真相输入也能合理推断。

阈值统一从 `Config.DESKTOP_DRIFT_RULES` 读取，**不要硬编码**，方便调试和后期调参。

---

## 八、前端状态机（单页 web）

```
STATE_IDLE
    │ 用户选择/拍摄照片
    ▼
STATE_PREVIEW
    │ 确认上传
    ▼
STATE_ANALYZING ──→ POST /api/analyze
    │
    ▼
STATE_QUESTIONING（如有追问）
    │ 用户回答
    ▼
STATE_DIAGNOSING ──→ POST /api/diagnose
    │
    ▼
STATE_RESULT
    │
    ├─→ 查看历史 → /api/pet/<id>/history
    ├─→ 打卡浇水 → POST /api/care/checkin（新增）
    └─→ 返回首页
```

**为什么不上前端框架**：状态机一共 6 个状态，原生 JS 完全能管。引入 React/Vue 等于多 200KB 包体 + 一套构建链路，对手机用户不友好。

---

## 九、配置管理

所有可调参数集中在两处：

- **`settings.json`**：运行时配置（mock_mode、上传大小、阈值、SSE 心跳间隔等），改了重启即可
- **`.env`**：API Key、敏感凭证，不进 git

`config.py` 负责合并这两者并暴露给业务代码。

**为什么不写死在代码里**：
比赛现场有可能需要临时调阈值、切 mock_mode、换 API Key，重启服务就够，不需要改代码。

---

## 十、与产品文档的对应关系

| 产品需求 | 技术实现位置 |
|---------|-------------|
| 桌面常驻零打扰 | `desktop/app/pet_window.py` 无边框窗 + 无音频依赖 |
| 状态视觉变化 | `desktop_api/behavior_scheduler.py` 驱动 → SSE → `presets.py` 切图 |
| 一键拍照低摩擦 | `templates/index.html` 一屏完成拍照 + 上传 |
| 一键打卡 | **待新增** `/api/care/checkin` + 前端打卡按钮 |
| 同品种 fallback | `presets.py` 的 `resolve_pet_image` 三级回落 |
| 异步专属 pet 生成 | **待新增** `/api/pets/generate` + `static/generated_pets/` |
| 长期成长档案 | `chat_memory.py` + `data/chat_memories/` |
| 网页聊天窗（后置） | 现有 `/api/pet/<id>/chat` + `chat_agent.py` |
| 状态切换气泡（后置） | `desktop/app/bubble.py` |

---

## 十一、关键决策（已对齐）

以下三项之前是开放问题，现已经讨论确定：

### 11.1 异步生成 worker：Flask 进程内开线程

不引入 Celery/RQ 等额外 infra。pet 资产异步生成跑在 Flask 进程的后台线程里。

**为什么**：Demo 阶段并无并发压力。引入消息队列等于多一份依赖、多一份部署文档、多一份调试链路，对一个比赛 demo 是负资产。**并行开发由旁边的队友另起一段功能负责**，不是靠分布式 worker 解决——人和人之间敲不同模块的代码就是最快的"并行"。

### 11.2 多 pet 切换：MVP 不做，单 pet 即可

`state.json` 保持单 pet 结构。

**为什么**：产品定位的核心是"用户那株植物的桌面化身"，单只就能完整呈现这个心智。多 pet 涉及切换 UI、列表管理、当前激活态等，全是工程债。等 MVP 跑通再考虑扩展。

### 11.3 `/api/care/checkin` 独立成接口，不复用 `PATCH /api/state`

新建独立接口。

**为什么**：打卡虽然在数据层面也是一次 state 更新，但它**同时要写 ChatMemory（成长档案）**。复用 PATCH 接口会让"哪种调用写档案、哪种不写"变成隐式约定，调用方很容易踩坑。语义接口让"这是一次养护行为"在调用现场就清晰可见。

---

## 十二、现有代码与资产盘点

接手项目时项目里已经存在两份代码：

| 路径 | 角色 | 说明 |
|------|------|------|
| `02-项目代码/src/` | **主开发分支** | 后续所有改动都基于这里 |
| `plant_pet/`（屎山归档） | 历史归档 | 不再修改，但有部分资产可搬运过来 |

### 12.1 src/ 现有可复用模块

桌面端（`src/desktop/`）和 Web 端（`src/web/`）的核心代码已经跑通，**不要重写**：

| 模块 | 文件 | 现状 |
|------|------|------|
| 桌面无边框常驻窗 | `desktop/app/pet_window.py` | ✅ 可用，支持拖拽/单击气泡/双击开网页/右键菜单 |
| 嵌入式 Flask 启动器 | `desktop/app/flask_launcher.py` | ✅ 可用，进程内启 Werkzeug，PyInstaller 友好 |
| SSE 状态订阅 | `desktop/app/state_client.py` | ✅ 可用 |
| pet+status 图片解析 | `desktop/app/presets.py` | ⚠️ 仅 `greenie` 完整映射，`succy` 缺失（见 12.3） |
| 系统托盘 | `desktop/app/tray.py` | ✅ 可用 |
| Flask 主应用 | `web/app.py` | ✅ 已挂载所有现有 API |
| desktop_api 蓝图 | `web/desktop_api/` | ✅ state_store + sse_broker + behavior_scheduler 都已实现 |
| ChatMemory | `web/chat_memory.py` | ✅ 已实现，文件存储 |
| 5 个 Agent | `web/agents/` | ✅ vision/question/refine/persona/chat 都在 |

### 12.2 src/ 缺失但 plant_pet/ 屎山里有的资产

**这些可以直接拷过来，不要自己重做**：

| 资产 | 屎山路径 | 应拷入 src 的位置 |
|------|---------|------------------|
| 多肉 5 状态 GIF | `plant_pet/plant_doctor/static/images/pets/pet_succy_{happy,thirsty,sleepy,sick,sad}.gif` | `src/web/static/images/pets/` |
| 仙人掌/向日葵 PNG | `plant_pet/plant_doctor/static/images/pets/pet_{cacty,sunny}.png` | `src/web/static/images/pets/`（备用品种） |
| PyInstaller 打包配置 | `plant_pet/PlantPet.spec` | 项目根（后期分发 exe 用） |
| 状态调试样例 | `plant_pet/test_state.json` | `src/` 任意位置（调试用） |

### 12.3 拷贝资产后需要同步修改的代码

拷完多肉 GIF 之后，需要把 `presets.py` 里 `succy` 的状态映射补全（屎山版已有正确代码可参考）：

```python
PET_STATUS_IMAGES = {
    'greenie': {
        'happy':   _img('/static/images/pets/pet_pothos_happy.gif'),
        'thirsty': _img('/static/images/pets/pet_pothos_sad.gif'),    # 暂用 sad 兼任
        'sick':    _img('/static/images/pets/pet_pothos_sick.gif'),
        'sleep':   _img('/static/images/pets/pet_pothos_sleepy.gif'),
        'dying':   _img('/static/images/pets/pet_pothos_dying.gif'),
    },
    'succy': {
        'happy':   _img('/static/images/pets/pet_succy_happy.gif'),
        'thirsty': _img('/static/images/pets/pet_succy_thirsty.gif'),
        'sick':    _img('/static/images/pets/pet_succy_sick.gif'),
        'sleep':   _img('/static/images/pets/pet_succy_sleepy.gif'),
        'dying':   _img('/static/images/pets/pet_succy_sad.gif'),
    },
}
```

### 12.4 状态命名规范化

屎山版用的状态名是 `healthy / sleepy / sad`，混搭了一些 `sunburn / hungry / pest` 这种细分。**新版统一收敛到 5 个**：`happy / thirsty / sick / sleep / dying`。

**为什么改名**：
- `healthy` → `happy`：与产品文档对齐，强调情绪表达而非诊断结果
- `sleepy` → `sleep`：动词形式更对应"状态"语义
- `sad` 不再单独存在：被 `dying` 吸收
- `sunburn / hungry / pest` 砍掉：MVP 不区分病因细分，统一走 `sick`

代码层面需要做的迁移：
- `presets.py` 的 key 全部改名
- `chat_memory.py` 写入历史时如果带 status 也要改
- `behavior_scheduler.py` 的漂移规则状态名要改
- 旧 `state.json` 里的 `lastStatus` 要做读时兼容（`healthy` → `happy` 等）
