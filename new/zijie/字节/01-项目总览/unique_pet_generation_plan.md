# 用户专属植物 Pet 生成技术方案

## 结论

这个方向可行，而且很适合成为 PlantPet 区别于普通桌面宠物的核心卖点。

关键不在于一开始就做到“几分钟内全自动生成一整套高质量动画宠物包”，而是把技术目标拆开：

1. **用户感知上**：这只 pet 来自我的真实植物，而不是系统随机给我的角色。
2. **技术实现上**：先用“视觉识别 + 身份档案 + 模板/状态包定制”做稳定 MVP，再把“AI 生成 canonical base + 状态动画包”作为异步增强能力。
3. **长期价值上**：pet 不应该每次拍照都重生一次，而是同一只 pet 随真实植物状态变化，形成陪伴关系和养成记忆。

所以建议产品表达为：

> 拍下你的植物，系统会为它建立一份植物身份档案，并生成一只绑定这株植物的专属桌面 pet。之后每次拍照、浇水、诊断、对话，都会更新这只 pet 的状态和记忆。

这比“普通桌宠 + 换皮肤”更有壁垒，因为用户投入的是自己的植物、自己的照片、自己的养护记录。

## 当前项目基础

项目现在已经具备做这件事的关键底座：

- `plant_doctor` 已经有植物照片分析、问诊、拟人化文案和 TTS。
- 前端已有 pet 创建流程：识别植物 -> 生成感进度页 -> 选择 pet -> 取名和选择性格 -> 进入主页。
- `petData` 已经作为核心状态在 Web 和桌面端之间同步。
- `plant_doctor/desktop_api` 已有 `/api/state` 和 `/api/state/events`，桌面端可通过 SSE 实时切换 pet 状态。
- `plant_pet_desktop` 已经能根据 `petId + lastStatus` 播放不同 GIF。
- `Plants/` 目录里已有角色生成工艺，包括 identity lock、canonical base、状态动画、sprite sheet manifest 的雏形。

当前缺口是：现在的“生成 pet”本质上还是从 `PET_PRESETS` 里推荐一个预设形象。下一步要把 `petId` 从“预设枚举”升级为“用户这株植物的身份资产”。

## 产品层定义

不要把“生成 pet”定义成单次图片生成任务。更准确的定义是：

```text
真实植物照片
  -> 植物身份档案
  -> 专属 pet 视觉身份
  -> 多状态动画资产
  -> 长期状态和记忆
```

其中“专属”来自四个维度：

- **物种专属**：绿萝、多肉、仙人掌、龟背竹等品种决定基本形态。
- **照片专属**：叶片颜色、形态、盆器、瑕疵、长势、拍摄到的特征进入视觉档案。
- **性格专属**：用户选择或系统推断温柔、活泼、傲娇、高冷、治愈等表达风格。
- **时间专属**：每次拍照、浇水、恢复、新叶、生病都会写入历史，pet 状态持续演化。

这样即使第一版视觉资产不是完全由 AI 从零画出来，用户也会感到“这是我的那株植物”。

## 推荐实现路径

### 阶段 1：轻量但可信的 MVP

目标：在不引入重型生成链路的情况下，先把“专属 pet”的产品心智跑通。

做法：

1. 拍照后由 VisionAgent 输出植物识别结果和健康状态。
2. 额外生成一份 `plantProfile`，包括物种、叶型、主色、盆器、状态、置信度、可见特征。
3. 根据 `plantProfile` 匹配基础角色族，例如 pothos / succulent / cactus / sunflower。
4. 对基础角色做轻量定制：名字、性格、主色偏移、盆器颜色、标志性小装饰、初始状态。
5. 生成一个 `assetPack` manifest，运行时统一从 manifest 里解析不同状态的图片。

这一步可以在几秒内完成，适合演示和比赛现场。对外可以说“根据你的植物照片生成专属 pet”，技术上是“识别驱动的参数化生成 + 预制状态包”，不会过度承诺。

### 阶段 2：异步生成 canonical base

目标：让这只 pet 的主形象真的由图片生成模型参与生成。

做法：

1. 从植物照片和 `plantProfile` 生成一段 identity lock。
2. 先只生成一张 canonical base，不一次性生成所有状态。
3. 对 canonical base 做自动后处理：抠透明背景、缩放、限制尺寸、生成预览。
4. 通过基础校验后，把这张 base 作为后续所有状态的身份锚点。
5. 用户可以先使用阶段 1 的 pet，等生成完成后无感替换为更专属的版本。

这是可行性的关键表达：不是“每次都重新画一只”，而是先锁定一只角色的身份，再围绕它扩展状态。

### 阶段 3：生成状态动画包

目标：为同一只 pet 生成多状态动画。

状态建议从最少集合开始：

```text
idle      日常待机
happy     健康开心
thirsty   缺水
sick      生病/不舒服
sleep     睡觉/久未互动
talking   对话
new_leaf  恢复或长新叶
dying     危急
```

每个状态生成时都引用 canonical base，避免“8 个状态像 8 只不同角色”。生成完成后产出：

```text
plant_doctor/static/generated_pets/{pet_uuid}/
  manifest.json
  base.png
  idle.gif
  happy.gif
  thirsty.gif
  sick.gif
  sleep.gif
  talking.gif
  new_leaf.gif
  dying.gif
```

`manifest.json` 示例：

```json
{
  "petUuid": "pet_20260523_x7a2",
  "base": "/static/generated_pets/pet_20260523_x7a2/base.png",
  "style": "chibi_pixel",
  "states": {
    "healthy": "/static/generated_pets/pet_20260523_x7a2/happy.gif",
    "thirsty": "/static/generated_pets/pet_20260523_x7a2/thirsty.gif",
    "sick": "/static/generated_pets/pet_20260523_x7a2/sick.gif",
    "sleepy": "/static/generated_pets/pet_20260523_x7a2/sleep.gif",
    "talking": "/static/generated_pets/pet_20260523_x7a2/talking.gif",
    "dying": "/static/generated_pets/pet_20260523_x7a2/dying.gif"
  },
  "fallbackPetId": "greenie",
  "validation": {
    "ok": true,
    "warnings": []
  }
}
```

## 数据结构建议

当前 `petData` 可以扩展为：

```json
{
  "petName": "萝萝",
  "personality": "治愈",
  "petId": "custom_pet_20260523_x7a2",
  "fallbackPetId": "greenie",
  "petType": "绿萝专属精灵",
  "plantProfile": {
    "plantName": "绿萝",
    "confidence": 0.86,
    "leafShape": "心形叶",
    "mainColor": "#6fbf4a",
    "potColor": "white",
    "visibleTraits": ["叶片偏大", "有少量黄叶", "藤蔓垂落"]
  },
  "assetPack": {
    "status": "ready",
    "manifestUrl": "/static/generated_pets/pet_20260523_x7a2/manifest.json"
  },
  "careMemory": {
    "lastWateredAt": null,
    "lastPhotoAt": "2026-05-23T15:40:00Z",
    "streakDays": 1
  },
  "lastStatus": "healthy",
  "lastThought": "今天叶子舒展开了，感觉很舒服。",
  "lastAdvice": "继续保持散射光，等表层土干了再浇水。",
  "history": []
}
```

这样桌面端不需要理解生成细节，只需要根据 `assetPack.manifestUrl + lastStatus` 找图。找不到就回落到 `fallbackPetId` 的预设图。

## 后端接口建议

新增一个生成任务接口，不要阻塞诊断接口：

```text
POST /api/pets/generate
  输入：image_url、plantProfile、personality、style
  输出：job_id、初始 fallback pet

GET /api/pets/generate/{job_id}
  输出：queued / generating_base / generating_states / ready / failed

GET /api/pets/{pet_uuid}/manifest
  输出：assetPack manifest
```

状态同步仍然走现有接口：

```text
POST /api/state
PATCH /api/state
GET /api/state/events
```

这样 Web、桌宠、生成服务三者解耦：生成慢一点也不影响用户先拥有一个可用 pet。

## 桌面端改造点

当前桌面端在 `plant_pet_desktop/app/presets.py` 里根据 `petId + status` 解析本地静态图。后续需要改成三层解析：

1. 如果 `petData.assetPack.manifestUrl` 可用，优先读取自定义 manifest。
2. 如果 manifest 没有某个状态，回落到 `fallbackPetId + status`。
3. 如果还是没有，回落到默认健康状态图。

这样可以渐进上线，不会因为某个用户的生成资产失败导致桌宠不可用。

## 长期陪伴机制

这个方向真正的产品壁垒不只是“生成一张可爱的图”，而是长期状态绑定。

建议建立这些机制：

- **拍照更新状态**：每次植物照片诊断后更新 `lastStatus`、`lastThought`、`lastAdvice`。
- **浇水/施肥记录**：用户点击“我浇水了”后，pet 状态可以从 thirsty 转向 recovering。
- **时间漂移**：现有 `BehaviorScheduler` 已经有久未互动自动变困、变渴的雏形，可以继续强化。
- **成长事件**：连续健康几天后触发 `new_leaf`，让 pet 真的“长大”。
- **记忆对话**：对话时引用历史，例如“你上周把我从缺水救回来了”。
- **状态不可逆细节**：轻微虫害、黄叶、剪枝可以变成视觉记忆，但不要频繁重画整只 pet。

核心原则：**生成一次身份，持续更新状态**。

## 风险和解决办法

### 风险 1：多状态生成不一致

这是最大风险。解决办法是使用 base-first 流程：

```text
先生成 canonical base
通过后固定 identity lock
再逐个生成状态
失败只重做单个状态
```

不要一次性让模型输出 6-8 个状态。

### 风险 2：生成耗时和成本不可控

解决办法：

- MVP 先用模板定制，秒级完成。
- 真正 AI 生成做异步任务。
- 用户先看到 fallback pet，生成完成后替换。
- 同一植物的资产缓存，不重复生成。
- 状态包按需生成，先生成 idle / happy / thirsty / sick / talking。

### 风险 3：用户照片质量差

解决办法：

- 低置信度时不要强行生成具体物种 pet。
- 先要求用户确认植物名称，项目里已经有手动确认入口。
- 生成身份档案时保留 `confidence` 和 `uncertainty_reason`。
- 视觉不确定时走泛植物精灵模板。

### 风险 4：产品变臃肿

解决办法是把第一版功能限制为三件事：

1. 拍照识别这是什么植物。
2. 生成或匹配一只绑定该植物的 pet。
3. 后续诊断只更新这只 pet 的状态，而不是反复生成新角色。

不要第一版就做复杂换装、商城、社区、完整 AI 动画编辑器。

## 演示表达建议

对外演示时可以这样讲：

> 市面上的桌宠大多是通用角色，用户喜欢的是角色本身。但 PlantPet 的核心不是又做一只宠物，而是把用户真实养的那株植物变成桌面上的陪伴角色。第一次拍照时，我们会识别植物、提取视觉特征、生成植物身份档案，并为它创建专属 pet。之后每次拍照、浇水和对话，都会更新同一只 pet 的健康状态、情绪和记忆。

技术亮点可以表达为：

- 多模态识别：从真实植物照片提取品种、健康、视觉特征。
- Identity lock：用结构化身份档案保证生成角色前后一致。
- 状态资产包：用 manifest 管理不同状态动画，Web 和桌面共用。
- 长期记忆：pet 状态由用户养护行为和真实植物变化驱动。
- 渐进生成：先秒级可用，再异步升级为更专属的 AI 生成形象。

## 最小落地清单

建议下一步只做这些：

1. 在 `petData` 里加入 `plantProfile`、`fallbackPetId`、`assetPack`。
2. 在前端生成页把“匹配预设 pet”包装成“创建植物身份档案 + 生成专属 pet”。
3. 新增 `static/generated_pets/` 目录规范和 manifest 解析逻辑。
4. 桌面端优先读取 custom manifest，失败时回落现有 `PET_STATUS_IMAGES`。
5. 先做一个假的 `custom_pet` 生成器：基于识别结果复制一套现有 GIF，并产出 manifest，打通链路。
6. 链路打通后，再接真正的 canonical base 生成服务。

这样工作量不大，但能把产品核心想法清晰展示出来，并为后续真正的图像生成留下干净接口。

