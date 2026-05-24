"""
PlantWhisper - 统一配置管理
Agent C 完善版本：增加更多运行时配置和兜底策略
"""

import os
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class Config:
    """Flask应用配置"""

    # 基础路径
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # 上传文件存储路径
    UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')
    AUDIO_FOLDER = os.path.join(BASE_DIR, 'static', 'audio')

    # Flask配置
    SECRET_KEY = os.environ.get('SECRET_KEY', 'plantwhisper-dev-key-2026')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB 最大上传限制

    # ==========================================
    # MOCK模式开关（黑客松现场关键兜底）
    # ==========================================
    MOCK_MODE = os.environ.get('MOCK_MODE', 'false').lower() == 'true'

    # ==========================================
    # 自动降级配置
    # ==========================================
    # 当 API 调用失败时，是否自动使用 Mock 数据兜底
    AUTO_FALLBACK = os.environ.get('AUTO_FALLBACK', 'true').lower() == 'true'

    # ==========================================
    # 大模型配置（OpenAI兼容格式）
    # ==========================================
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://ark.cn-beijing.volces.com/api/v3')
    LLM_API_KEY = os.environ.get('LLM_API_KEY', '')
    LLM_MODEL = os.environ.get('LLM_MODEL', '')        # 视觉模型endpoint
    TEXT_MODEL = os.environ.get('TEXT_MODEL', '')       # 文本模型endpoint

    # 请求配置
    LLM_TIMEOUT = int(os.environ.get('LLM_TIMEOUT', '10'))
    LLM_MAX_RETRIES = int(os.environ.get('LLM_MAX_RETRIES', '2'))

    # ==========================================
    # TTS配置
    # ==========================================
    USE_EDGE_TTS = os.environ.get('USE_EDGE_TTS', 'false').lower() == 'true'
    TTS_BASE_URL = os.environ.get('TTS_BASE_URL', 'https://openspeech.bytedance.com/api/v1/tts')
    TTS_API_KEY = os.environ.get('TTS_API_KEY', '')
    TTS_VOICE_ID = os.environ.get('TTS_VOICE_ID', 'zh_female_wanwanxiaohe_moon_bigtts')

    # Edge-TTS 保底音色配置
    EDGE_TTS_VOICE_MAP = {
        '开心': 'zh-CN-XiaoxiaoNeural',
        '撒娇': 'zh-CN-XiaoxiaoNeural',
        '委屈': 'zh-CN-XiaoyiNeural',
        '焦虑': 'zh-CN-YunjianNeural',
        '坦诚': 'zh-CN-YunxiNeural',
        'default': 'zh-CN-XiaoxiaoNeural',
    }

    # ==========================================
    # 会话配置
    # ==========================================
    SESSION_TIMEOUT = 1800  # 30分钟

    # ==========================================
    # 前端配置（可传递给前端）
    # ==========================================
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
            {"vision": bool, "text": bool, "tts_bytedance": bool, "tts_edge": bool}
        """
        has_key = bool(cls.LLM_API_KEY)
        return {
            "vision": has_key and bool(cls.LLM_MODEL),
            "text": has_key and bool(cls.TEXT_MODEL),
            "tts_bytedance": bool(cls.TTS_API_KEY) and not cls.USE_EDGE_TTS,
            "tts_edge": cls.USE_EDGE_TTS,
        }
