"""
PlantPet - 统一配置管理
Agent C 完善版本：增加 .env 自动加载、Gemini 兼容配置
新增：settings.json 本地配置文件支持（.env 优先级更高）
"""

import os
import json
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# ── 1. 加载 settings.json ─────────────────────────────────────────
def _load_settings() -> dict:
    settings_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 'settings.json'
    )
    if os.path.exists(settings_path):
        try:
            with open(settings_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            logging.info(f"[Config] 已加载 settings.json: {settings_path}")
            return data
        except Exception as e:
            logging.warning(f"[Config] settings.json 加载失败: {e}")
    return {}

_SETTINGS = _load_settings()


def _s(path: str, default=None):
    """按点号路径从 settings.json 取值，如 'flask.host'"""
    obj = _SETTINGS
    for key in path.split('.'):
        if isinstance(obj, dict) and key in obj:
            obj = obj[key]
        else:
            return default
    return obj


# ── 2. 加载 .env（覆盖 settings.json）───────────────────────────────
try:
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if os.path.exists(env_path):
        load_dotenv(env_path, override=True)
        logging.info(f"[Config] 已加载 .env 文件: {env_path}")
    else:
        logging.warning(f"[Config] 未找到 .env 文件，使用 settings.json 或默认值")
except ImportError:
    logging.info("[Config] python-dotenv 未安装，跳过 .env 加载")


class Config:
    """Flask应用配置（优先级：环境变量 > .env > settings.json > 硬编码默认值）"""

    # 基础路径
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # 上传文件存储路径
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')

    # Flask配置
    SECRET_KEY = os.environ.get('SECRET_KEY', 'plantpet-dev-key-change-me')
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_CONTENT_LENGTH', _s('upload.max_content_length', 16 * 1024 * 1024)))

    # 允许的图片扩展名
    ALLOWED_EXTENSIONS = set(os.environ.get('ALLOWED_EXTENSIONS', ','.join(_s('upload.allowed_extensions', ['png', 'jpg', 'jpeg', 'webp']))).split(','))

    # Flask 运行参数（可从 settings.json 配置）
    FLASK_HOST = _s('flask.host', '0.0.0.0')
    FLASK_PORT = int(os.environ.get('FLASK_PORT', _s('flask.port', 5010)))
    FLASK_DEBUG = _s('flask.debug', False)

    # 文件清理参数
    CLEANUP_MAX_AGE_DAYS = _s('upload.cleanup_max_age_days', 7)
    CLEANUP_MAX_FILES = _s('upload.cleanup_max_files', 100)

    # ==========================================
    # MOCK模式开关（黑客松现场关键兜底）
    # ==========================================
    MOCK_MODE = os.environ.get('MOCK_MODE', 'false').lower() == 'true'

    # ==========================================
    # 自动降级配置
    # ==========================================
    # 当 API 调用失败时，是否自动使用 Mock 数据兜底
    AUTO_FALLBACK = os.environ.get('AUTO_FALLBACK', 'true').lower() == 'true'

    # Mock 权重分布（可从 settings.json 配置）
    MOCK_WEIGHTS = _s('mock.severity_weights', {
        'healthy': 5, 'mild': 15, 'moderate': 40, 'severe': 25, 'critical': 15
    })

    # ==========================================
    # 大模型配置（OpenAI兼容格式）
    # ==========================================
    # 支持 Gemini、字节方舟、OpenAI 等任何 OpenAI 兼容接口
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://ark.cn-beijing.volces.com/api/v3')
    LLM_API_KEY = os.environ.get('LLM_API_KEY', '')
    LLM_MODEL = os.environ.get('LLM_MODEL', '')        # 视觉/多模态模型
    TEXT_MODEL = os.environ.get('TEXT_MODEL', '')      # 文本模型（可复用视觉模型）

    # 请求配置
    LLM_TIMEOUT = int(os.environ.get('LLM_TIMEOUT', _s('llm.timeout', 30)))
    LLM_MAX_RETRIES = int(os.environ.get('LLM_MAX_RETRIES', _s('llm.max_retries', 2)))
    LLM_VERIFY_SSL = os.environ.get('LLM_VERIFY_SSL', str(_s('llm.verify_ssl', True))).lower() == 'true'


    # ==========================================
    # 多模型切换配置（GPT-4o / Kimi / 豆包 Doubao / Qwen）
    # ==========================================
    # Vision: 图片识别用 GPT-4o（视觉能力强）
    # Text:  语言交互用 Kimi（中文理解好、长上下文）
    VISION_PROVIDER = os.environ.get('VISION_PROVIDER', 'gpt4o').lower()  # 'gpt4o' | 'qwen' | 'doubao'
    TEXT_PROVIDER = os.environ.get('TEXT_PROVIDER', 'qwen').lower()       # 'gpt4o' | 'qwen' | 'doubao'

    # --- GPT-4o 配置 ---
    GPT4O_BASE_URL = os.environ.get('GPT4O_BASE_URL', 'https://api.openai.com/v1')
    GPT4O_API_KEY = os.environ.get('GPT4O_API_KEY', '')
    GPT4O_VISION_MODEL = os.environ.get('GPT4O_VISION_MODEL', 'gpt-4o')
    GPT4O_TEXT_MODEL = os.environ.get('GPT4O_TEXT_MODEL', 'gpt-4o-mini')

    # --- 豆包 Doubao 配置 ---
    DOUBAO_BASE_URL = os.environ.get('DOUBAO_BASE_URL', 'https://ark.cn-beijing.volces.com/api/v3')
    DOUBAO_API_KEY = os.environ.get('DOUBAO_API_KEY', '')
    DOUBAO_VISION_MODEL = os.environ.get('DOUBAO_VISION_MODEL', '')
    DOUBAO_TEXT_MODEL = os.environ.get('DOUBAO_TEXT_MODEL', '')

    # --- 通义千问 Qwen 配置 ---
    QWEN_BASE_URL = os.environ.get('QWEN_BASE_URL', '')
    QWEN_API_KEY = os.environ.get('QWEN_API_KEY', '')
    QWEN_VISION_MODEL = os.environ.get('QWEN_VISION_MODEL', 'qwen-vl-plus')
    QWEN_TEXT_MODEL = os.environ.get('QWEN_TEXT_MODEL', 'qwen-plus')

    # --- Kimi (Moonshot AI) 配置 ---
    # Base URL: https://api.moonshot.cn/v1
    # 文本模型: moonshot-v1-8k / moonshot-v1-32k / moonshot-v1-128k
    # 视觉模型: moonshot-v1-32k-vision-preview（如需要）
    KIMI_BASE_URL = os.environ.get('KIMI_BASE_URL', 'https://api.moonshot.cn/v1')
    KIMI_API_KEY = os.environ.get('KIMI_API_KEY', '')
    KIMI_VISION_MODEL = os.environ.get('KIMI_VISION_MODEL', 'moonshot-v1-32k-vision-preview')
    KIMI_TEXT_MODEL = os.environ.get('KIMI_TEXT_MODEL', 'moonshot-v1-32k')

    # ==========================================
    # 视觉模型兼容性配置
    # ==========================================
    # OpenAI 兼容的 image_url 支持 detail 参数 (low/high/auto)。
    # 某些中转站（尤其是转发到 Qwen-VL 时）遇到 detail 字段会报错。
    # 如遇此类错误，请设为 false 或留空。
    VISION_DETAIL = os.environ.get('VISION_DETAIL', 'high').strip()

    # ==========================================
    # Gemini 兼容配置
    # ==========================================
    # 某些 Gemini 中转站不支持 role="system"，需要合并到 user message 中
    # 如果你的中转站报错 "system role is not supported"，请设为 true
    GEMINI_MERGE_SYSTEM_PROMPT = os.environ.get('GEMINI_MERGE_SYSTEM_PROMPT', 'false').lower() == 'true'

    # ==========================================
    # 会话配置
    # ==========================================
    SESSION_TIMEOUT = int(os.environ.get('SESSION_TIMEOUT', _s('session.timeout', 1800)))

    # ==========================================
    # ChatMemory 配置
    # ==========================================
    CHAT_MEMORY_MAX_CONVERSATIONS = _s('chat_memory.max_conversations', 50)
    CHAT_MEMORY_PROMPT_MAX_ENTRIES = _s('chat_memory.prompt_max_entries', 5)
    CHAT_MEMORY_MONOLOGUE_TRUNCATION = _s('chat_memory.monologue_truncation', 60)
    CHAT_MEMORY_USER_MSG_TRUNCATION = _s('chat_memory.user_msg_truncation', 40)
    CHAT_MEMORY_AI_RESP_TRUNCATION = _s('chat_memory.ai_resp_truncation', 60)

    # ==========================================
    # Desktop API 配置
    # ==========================================
    DESKTOP_STATE_FILE_NAME = _s('desktop_api.state_file_name', 'PlantPet/state.json')
    DESKTOP_DRIFT_INTERVAL = _s('desktop_api.drift_check_interval', 1800)
    DESKTOP_DRIFT_RULES = _s('desktop_drift_rules', {
        'thirsty_after_hours': 48,
        'sleep_after_hours': 8,
    })
    DESKTOP_HISTORY_LIMIT = _s('desktop_api.history_limit', 30)
    DESKTOP_AUTO_ADVICE = _s('desktop_api.auto_advice', '该来看看我啦~')

    # ==========================================
    # SSE 配置
    # ==========================================
    SSE_KEEPALIVE_INTERVAL = _s('sse.keepalive_interval', 15)
    SSE_QUEUE_MAXSIZE = _s('sse.queue_maxsize', 100)

    # ==========================================
    # 前端配置（可传递给前端）
    # ==========================================
    @classmethod
    def get_llm_config(cls, provider: str = None, is_vision: bool = False) -> dict:
        """获取指定 provider 的 LLM 配置
        
        优先级：
        1. provider-specific 配置 (如 QWEN_BASE_URL)
        2. 通用配置 LLM_BASE_URL / LLM_API_KEY / LLM_MODEL / TEXT_MODEL
        3. 跨 provider 回退 (如 qwen 回退到 gpt4o 配置，用于统一代理平台)
        4. 默认值
        """
        provider = provider or (cls.VISION_PROVIDER if is_vision else cls.TEXT_PROVIDER)
        
        # 通用回退配置
        fallback_url = cls.LLM_BASE_URL
        fallback_key = cls.LLM_API_KEY
        fallback_model = cls.LLM_MODEL if is_vision else cls.TEXT_MODEL
        
        # GPT-4o 专用回退
        gpt4o_url = cls.GPT4O_BASE_URL or fallback_url
        gpt4o_key = cls.GPT4O_API_KEY or fallback_key
        
        if provider == 'gpt4o':
            return {
                'base_url': cls.GPT4O_BASE_URL or fallback_url,
                'api_key': cls.GPT4O_API_KEY or fallback_key,
                'model': (cls.GPT4O_VISION_MODEL if is_vision else cls.GPT4O_TEXT_MODEL) or fallback_model,
            }
        if provider == 'kimi':
            return {
                'base_url': cls.KIMI_BASE_URL or fallback_url or gpt4o_url,
                'api_key': cls.KIMI_API_KEY or fallback_key or gpt4o_key,
                'model': (cls.KIMI_VISION_MODEL if is_vision else cls.KIMI_TEXT_MODEL) or fallback_model,
            }
        if provider == 'qwen':
            return {
                'base_url': cls.QWEN_BASE_URL or fallback_url or gpt4o_url,
                'api_key': cls.QWEN_API_KEY or fallback_key or gpt4o_key,
                'model': (cls.QWEN_VISION_MODEL if is_vision else cls.QWEN_TEXT_MODEL) or fallback_model,
            }
        # 默认 doubao
        return {
            'base_url': cls.DOUBAO_BASE_URL or fallback_url or gpt4o_url,
            'api_key': cls.DOUBAO_API_KEY or fallback_key or gpt4o_key,
            'model': (cls.DOUBAO_VISION_MODEL if is_vision else cls.DOUBAO_TEXT_MODEL) or fallback_model,
        }

    @classmethod
    def to_frontend_dict(cls):
        """导出可暴露给前端的配置"""
        return {
            'mock_mode': cls.MOCK_MODE,
            'max_upload_size': cls.MAX_CONTENT_LENGTH,
        }

    @classmethod
    def check_api_ready(cls) -> dict:
        """
        检查各 API 配置是否就绪
        Returns:
            {"vision": bool, "text": bool}
        """
        def _vision_ready(provider):
            cfg = cls.get_llm_config(provider=provider, is_vision=True)
            return bool(cfg['base_url']) and bool(cfg['api_key']) and bool(cfg['model'])
        
        def _text_ready(provider):
            cfg = cls.get_llm_config(provider=provider, is_vision=False)
            return bool(cfg['base_url']) and bool(cfg['api_key']) and bool(cfg['model'])
        
        return {
            "vision": _vision_ready(cls.VISION_PROVIDER),
            "text": _text_ready(cls.TEXT_PROVIDER),

        }
