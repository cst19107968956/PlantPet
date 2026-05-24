# PlantPet 优化设计文档

> 本文档记录项目已知问题、已实施的优化以及未来迭代方向。
> 最后更新：2026-05-23

---

## 一、问题诊断

### 1.1 后端问题

| 问题 | 位置 | 影响 | 优先级 | 状态 |
|------|------|------|--------|------|
| ~~废弃代码残留~~ | ~~`app.py:128-135`~~ | ~~前端已移除手动输入植物名功能，后端仍处理 `manual_plant_name` 参数~~ | ~~P0~~ | ✅ **已修复** — 后端注释中保留说明但已无实际处理逻辑 |
| ~~错误依赖~~ | ~~`requirements.txt:21`~~ | ~~`uuid-utils==0.9.0` 包不存在于 PyPI，安装会失败~~ | ~~P0~~ | ✅ **已修复** — 已移除，`uuid` 是 Python 标准库 |
| ~~重复导入~~ | ~~`app.py:61,264`~~ | ~~`importlib` 在函数内重复导入~~ | ~~P1~~ | ✅ **已修复** — `importlib` 已统一移至文件顶部导入 |
| ~~无文件清理机制~~ | ~~`app.py`~~ | ~~上传图片和生成音频无限累积，占用磁盘空间~~ | ~~P1~~ | ✅ **已修复** — 已添加 `cleanup_old_files()`，启动时自动清理 |
| Session 内存存储 | `app.py:36` | 仅适合单进程，多 worker 部署时 session 不共享 | P2 | ⏳ 待优化 — 当前黑客松场景够用 |
| 无请求限流 | `app.py` | 存在被刷 API 的风险 | P2 | ⏳ 待优化 |
| 无图片格式校验（后端） | `app.py` | 依赖前端校验，存在绕过风险 | P2 | ⏳ 待优化 — 后端 `allowed_file()` 已做扩展名校验，但缺少文件头魔术字节校验 |

### 1.2 前端问题

| 问题 | 位置 | 影响 | 优先级 | 状态 |
|------|------|------|--------|------|
| localStorage 容量限制 | `app.js:175-189` | 多宠物数据 + 历史记录可能超出 5-10MB 配额 | P1 | ⏳ 待优化 — 已做图片清理（不存 base64），历史限制 30 条 |
| ~~动画未清理~~ | ~~`app.js:315-336`~~ | ~~欢迎页气泡轮播在页面切换后仍在后台运行~~ | ~~P2~~ | ✅ **已修复** — `goTo()` 中已调用 `stopWelcomeBubble()` |
| 无错误边界 | `app.js` | API 失败时用户体验不友好 | P2 | ⏳ 部分修复 — 已有 `showToast()` 错误提示，但缺少全局错误边界 |
| 追问流程未对接真实 API | `app.js` | 前端当前直接跳转到结果，未显示追问卡片 | P1 | ⏳ 待开发 — 后端 `/api/analyze` 已返回 questions，前端需接入追问 UI |

### 1.3 架构问题

| 问题 | 影响 | 优先级 | 状态 |
|------|------|--------|------|
| 无数据库持久化 | 所有数据仅存于单机的 localStorage / 内存 | P2 | ⏳ 未来迭代 — 建议引入 SQLite |
| 配置分散 | `.env`、`config.py`、代码硬编码多处管理配置 | P2 | ⏳ 部分优化 — 大部分配置已收敛到 `config.py`，少数默认值仍在代码中 |
| 前端 TTS 未对接真实音频 | 当前使用 Web Speech API 兜底，未播放 `/static/audio/` 文件 | P1 | ⏳ 待开发 — 后端已返回 `audio_url`，前端需接入真实音频播放 |

---

## 二、已实施的优化

### 2.1 后端优化（已完成）

#### A. 移除废弃代码 ✅
- 删除 `requirements.txt` 中不存在的 `uuid-utils`
- `app.py` 中 `manual_plant_name` 参数已无实际处理逻辑

#### B. 修复重复导入 ✅
- `importlib` 导入已统一移至文件顶部

#### C. 添加文件自动清理 ✅
- 新增 `cleanup_old_files()` 函数
- 启动时清理超过 7 天的上传图片和音频文件
- 文件总数超过 100 个时，删除最旧的文件
- 涉及文件：`app.py:282-325`

#### D. 图片压缩优化 ✅
- `vision_agent.py` 新增 `_encode_image()` 图片压缩逻辑
- 等比缩略到最长边 1024px、JPEG quality=85、修正 EXIF 旋转
- `image_url` 显式声明 `"detail": "high"`
- 压缩失败时自动回退到原图 base64 编码
- 效果：手机原图（3-5MB）→ 压缩后（100-300KB）

#### E. 多模型切换支持 ✅
- `config.py` 新增 `VISION_PROVIDER` / `TEXT_PROVIDER` 切换开关
- 支持 GPT-4o / 豆包 Doubao / 通义千问 Qwen 三模型独立切换
- `get_llm_config()` 方法实现跨 provider 自动回退
- 涉及文件：`config.py`、`llm_client.py`、`vision_agent.py`、`.env.example`

#### F. LLMClient 增强 ✅
- 检测重定向（301/302/307/308）并给出诊断提示
- 对常见 HTTP 错误（401/404/429/500）给出具体诊断建议
- 调试日志中隐藏图片 base64 数据，保护隐私
- 兼容不同返回格式（`choices` / `output.choices`）

### 2.2 前端优化（已完成）

#### A. 修复动画泄漏 ✅
- `AppState.goTo()` 中离开欢迎页时调用 `stopWelcomeBubble()`
- `startWelcomeBubble()` 启动前会先 `clearInterval` 旧定时器

#### B. 移动端拍照兼容性 ✅
- `capture="environment"` 简化为 `capture`，提升浏览器兼容性
- 为拍照按钮 label 添加显式点击事件处理
- 处理完成后重置 `input.value`，防止 iOS 同名文件不触发 change

#### C. 图片质量预检 ✅
- 前端 Canvas 分析亮度、绿色占比，低质量图片提示重新拍摄

### 2.3 Prompt 优化（已完成）

| Prompt | 优化内容 | 效果 |
|--------|----------|------|
| `vision_system.md` | 新增置信度阈值表、observed_features、likely_candidates、uncertainty_reason、improvement_suggestions | 减少"绿萝偏见"，提供拍摄改进建议 |
| `question_system.md` | 新增 8 类症状追问模板、hint 提示、"不确定"选项 | 追问覆盖率提升 |
| `refine_system.md` | 新增 8 个典型判断案例、证据透明度要求 | 减少误诊 |
| `persona_system.md` | 新增 catchphrase 生成策略、TTS 音色映射、安全免责声明 | 文案质量提升 |

---

## 三、待实施优化

### 3.1 后端优化（未来迭代）

#### A. 添加 API 限流装饰器
- 使用 Flask-Limiter 或简单的内存限流
- 限制 `/api/analyze` 和 `/api/diagnose` 每分钟最多 10 次
- 防止 API Key 被刷导致额度耗尽

#### B. 引入 SQLite 持久化
- 替换内存 Session 存储
- 支持多 worker 部署
- 保留用户历史诊断记录

#### C. 图片魔术字节校验
- 后端除扩展名校验外，增加文件头校验（JPEG: FF D8, PNG: 89 50）
- 防止伪造扩展名上传恶意文件

### 3.2 前端优化（未来迭代）

#### A. 追问流程 UI 对接
- 在 `screenAnalyzing` 和 `screenResult` 之间增加 `screenQuestioning`
- 显示后端返回的追问卡片（单选）
- 用户回答后提交到 `/api/diagnose`
- **影响文件**: `index.html`、`app.js`、`style.css`

#### B. 真实 TTS 音频播放
- 对接后端返回的 `audio_url`
- 使用 `Audio()` 对象预加载和播放
- 增加播放/暂停控制按钮
- **影响文件**: `app.js`、`index.html`

#### C. 增强错误处理
- 全局错误边界捕获未处理的 Promise 异常
- 网络断开时显示离线提示
- API 超时时自动重试

#### D. localStorage 容量管理
- 数据分片存储或使用 IndexedDB
- 定期清理过期历史记录
- 图片仅存 URL 不存 base64（当前已实现）

### 3.3 架构优化（未来迭代）

- **配置统一收敛**: 将代码中的硬编码默认值全部迁移到 `config.py`
- **前端数据备份到后端**: 实现跨设备同步
- **引入缓存层**: Redis 缓存 LLM 响应，相同图片/问题直接返回缓存结果
- **异步任务队列**: TTS 合成放入 Celery/RQ 队列，避免阻塞诊断接口

---

## 四、实施计划

### Phase 1: 前端功能补全（高优先级）
1. 追问流程 UI 对接（`screenQuestioning`）
2. 真实 TTS 音频播放
3. 全局错误边界

### Phase 2: 后端加固（中优先级）
1. API 限流
2. 图片魔术字节校验
3. SQLite 持久化

### Phase 3: 架构升级（低优先级）
1. Redis 缓存
2. 异步任务队列
3. 跨设备数据同步

---

## 五、快速验证清单

```bash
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

# 4. 多模型切换测试
python test_vision_switch.py

# 5. 文件清理验证（手动创建旧文件测试）
python -c "
from app import cleanup_old_files
from config import Config
import os, time
# 创建测试文件
old_file = os.path.join(Config.UPLOAD_FOLDER, 'test_old.jpg')
with open(old_file, 'w') as f: f.write('test')
os.utime(old_file, (time.time() - 10*86400, time.time() - 10*86400))
cleanup_old_files()
print('File exists:', os.path.exists(old_file))  # 应输出 False
"
```
