"""
Vision Agent - 视觉诊断Agent
职责：识别植物品种 + 诊断疑似病症
Agent C 实现版本：接入真实视觉大模型（字节方舟 / Doubao / GPT-4o）
"""

import os
import base64
import logging
from config import Config
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class VisionAgent:
    """视觉诊断Agent"""

    SYSTEM_PROMPT_PATH = os.path.join(
        os.path.dirname(__file__), 'prompts', 'vision_system.md'
    )

    @classmethod
    def analyze(cls, image_path: str) -> dict:
        """
        分析植物图片，返回结构化诊断结果

        Args:
            image_path: 图片文件路径

        Returns:
            结构化诊断字典
        """
        # 1. 编码图片
        try:
            base64_image = cls._encode_image(image_path)
        except Exception as e:
            logger.error(f"[Vision] 图片编码失败: {e}")
            return cls._fallback_response("图片读取失败")

        # 2. 加载 System Prompt
        system_prompt = cls._load_system_prompt()

        # 3. 构造视觉模型消息（OpenAI 兼容格式）
        messages = [
            {"role": "system", "content": system_prompt or "你是一位专业的植物病理学家和园艺专家。"},
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "请仔细观察这张植物照片，识别植物品种并诊断疑似病症。"
                            "必须按要求的 JSON 格式输出，不要包含任何解释性文字。"
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        },
                    },
                ],
            },
        ]

        # 4. 调用视觉大模型
        content = LLMClient.chat_completion_with_image(
            messages=messages,
            model=Config.LLM_MODEL,
            temperature=0.2,
            max_tokens=2048,
            timeout=Config.LLM_TIMEOUT,
            max_retries=Config.LLM_MAX_RETRIES,
        )

        if content is None:
            logger.warning("[Vision] 视觉模型调用失败，返回兜底数据")
            return cls._fallback_response("模型调用失败")

        # 5. 提取 JSON
        result = LLMClient.extract_json(content)
        if result is None:
            logger.warning("[Vision] 无法解析模型返回的 JSON，尝试文本提取")
            # 尝试从文本中手动提取关键信息
            result = cls._parse_from_text(content)

        # 6. 验证并补全字段
        result = cls._validate_output(result)
        logger.info(f"[Vision] 诊断完成: {result.get('plant_name')} / {result.get('severity')} / 置信度{result.get('confidence')}")
        return result

    @classmethod
    def _encode_image(cls, image_path: str) -> str:
        """将图片编码为 base64 字符串"""
        with open(image_path, 'rb') as f:
            return base64.b64encode(f.read()).decode('utf-8')

    @classmethod
    def _load_system_prompt(cls) -> str:
        """加载 System Prompt"""
        if os.path.exists(cls.SYSTEM_PROMPT_PATH):
            with open(cls.SYSTEM_PROMPT_PATH, 'r', encoding='utf-8') as f:
                return f.read()
        return ""

    @classmethod
    def _validate_output(cls, result: dict) -> dict:
        """验证并补全输出字段"""
        if not isinstance(result, dict):
            result = {}
        required_fields = [
            'plant_name', 'plant_name_en', 'plant_profile', 'symptoms',
            'severity', 'diagnosis', 'causes', 'confidence',
            'seasonal_context', 'growth_stage'
        ]
        for field in required_fields:
            if field not in result:
                if field == 'confidence':
                    result[field] = 0.0
                elif field == 'causes' or field == 'symptoms':
                    result[field] = []
                else:
                    result[field] = "未知"
        # severity 标准化
        severity = result.get('severity', '')
        valid_severities = ['健康', '轻微', '中等', '严重', '危重']
        if severity not in valid_severities:
            # 尝试模糊匹配
            for v in valid_severities:
                if v in severity:
                    result['severity'] = v
                    break
            else:
                result['severity'] = '轻微'
        return result

    @classmethod
    def _fallback_response(cls, reason: str) -> dict:
        """失败时的兜底响应"""
        return {
            "plant_name": "未知植物",
            "plant_name_en": "Unknown",
            "plant_profile": "无法识别",
            "symptoms": ["无法从图片中判断"],
            "severity": "轻微",
            "diagnosis": f"视觉诊断失败：{reason}。请尝试重新上传清晰照片。",
            "causes": [],
            "confidence": 0.0,
            "seasonal_context": "无法判断",
            "growth_stage": "未知"
        }

    @classmethod
    def _parse_from_text(cls, text: str) -> dict:
        """从非结构化文本中尽量提取关键信息"""
        result = {}
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if '植物名' in line or '名称' in line:
                result['plant_name'] = line.split('：', 1)[-1].split(':', 1)[-1].strip()
            elif '严重' in line:
                for s in ['健康', '轻微', '中等', '严重', '危重']:
                    if s in line:
                        result['severity'] = s
                        break
            elif '置信度' in line or 'confidence' in line.lower():
                try:
                    import re
                    match = re.search(r'([0-9.]+)', line)
                    if match:
                        result['confidence'] = float(match.group(1))
                except Exception:
                    pass
        return result
