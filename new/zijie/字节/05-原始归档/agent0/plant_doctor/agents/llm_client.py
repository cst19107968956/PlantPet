"""
LLM Client - 统一大模型调用封装
职责：封装 OpenAI 兼容格式的 API 调用，提供重试、超时、错误降级机制
Agent C 核心基础设施
"""

import os
import json
import time
import logging
from typing import Optional, List, Dict, Any

import requests
from config import Config

logger = logging.getLogger(__name__)


class LLMClient:
    """统一 LLM HTTP 客户端（OpenAI 兼容格式）"""

    @classmethod
    def chat_completion(
        cls,
        messages: List[Dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
    ) -> Optional[str]:
        """
        调用文本大模型，返回生成的文本内容

        Args:
            messages: OpenAI 格式的消息列表
            model: 模型 ID，默认使用 Config.TEXT_MODEL
            temperature: 采样温度
            max_tokens: 最大生成 token 数
            timeout: 请求超时（秒）
            max_retries: 最大重试次数

        Returns:
            生成的文本内容，失败时返回 None
        """
        model = model or Config.TEXT_MODEL or Config.LLM_MODEL
        if not model:
            logger.warning("[LLM] 未配置模型 ID，跳过调用")
            return None

        timeout = timeout or Config.LLM_TIMEOUT
        max_retries = max_retries if max_retries is not None else Config.LLM_MAX_RETRIES

        url = f"{Config.LLM_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {Config.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        last_error = None
        for attempt in range(max_retries + 1):
            try:
                logger.info(f"[LLM] 请求 attempt={attempt+1}/{max_retries+1} model={model}")
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                logger.info(f"[LLM] 请求成功，生成 {len(content)} 字符")
                return content
            except requests.exceptions.Timeout:
                last_error = "timeout"
                logger.warning(f"[LLM] 请求超时 (attempt {attempt+1})")
            except requests.exceptions.HTTPError as e:
                last_error = f"http_error:{e.response.status_code}"
                logger.warning(f"[LLM] HTTP 错误 (attempt {attempt+1}): {e.response.status_code} {e.response.text[:200]}")
            except Exception as e:
                last_error = f"exception:{type(e).__name__}"
                logger.warning(f"[LLM] 请求异常 (attempt {attempt+1}): {e}")

            if attempt < max_retries:
                wait = 1.5 ** attempt  # 指数退避
                logger.info(f"[LLM] 等待 {wait:.1f}s 后重试...")
                time.sleep(wait)

        logger.error(f"[LLM] 请求最终失败: {last_error}")
        return None

    @classmethod
    def chat_completion_with_image(
        cls,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
    ) -> Optional[str]:
        """
        调用视觉大模型（支持图片输入）

        Args:
            messages: 包含 image_url 类型的消息列表
            model: 视觉模型 ID，默认使用 Config.LLM_MODEL
            temperature: 采样温度
            max_tokens: 最大生成 token 数
            timeout: 请求超时（秒）
            max_retries: 最大重试次数

        Returns:
            生成的文本内容，失败时返回 None
        """
        model = model or Config.LLM_MODEL or Config.TEXT_MODEL
        if not model:
            logger.warning("[LLM-Vision] 未配置视觉模型 ID，跳过调用")
            return None

        timeout = timeout or Config.LLM_TIMEOUT
        max_retries = max_retries if max_retries is not None else Config.LLM_MAX_RETRIES

        url = f"{Config.LLM_BASE_URL}/chat/completions"
        headers = {
            "Authorization": f"Bearer {Config.LLM_API_KEY}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        last_error = None
        for attempt in range(max_retries + 1):
            try:
                logger.info(f"[LLM-Vision] 请求 attempt={attempt+1}/{max_retries+1} model={model}")
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
                resp.raise_for_status()
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                logger.info(f"[LLM-Vision] 请求成功，生成 {len(content)} 字符")
                return content
            except requests.exceptions.Timeout:
                last_error = "timeout"
                logger.warning(f"[LLM-Vision] 请求超时 (attempt {attempt+1})")
            except requests.exceptions.HTTPError as e:
                last_error = f"http_error:{e.response.status_code}"
                logger.warning(f"[LLM-Vision] HTTP 错误 (attempt {attempt+1}): {e.response.status_code}")
            except Exception as e:
                last_error = f"exception:{type(e).__name__}"
                logger.warning(f"[LLM-Vision] 请求异常 (attempt {attempt+1}): {e}")

            if attempt < max_retries:
                wait = 1.5 ** attempt
                logger.info(f"[LLM-Vision] 等待 {wait:.1f}s 后重试...")
                time.sleep(wait)

        logger.error(f"[LLM-Vision] 请求最终失败: {last_error}")
        return None

    @classmethod
    def extract_json(cls, text: str) -> Optional[Dict[str, Any]]:
        """
        从 LLM 返回的文本中提取 JSON 对象
        支持 ```json ... ``` 代码块和纯 JSON 字符串
        """
        if not text:
            return None

        text = text.strip()

        # 尝试提取代码块
        if "```json" in text:
            start = text.find("```json") + len("```json")
            end = text.find("```", start)
            if end != -1:
                json_str = text[start:end].strip()
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    pass

        if "```" in text:
            start = text.find("```") + len("```")
            end = text.find("```", start)
            if end != -1:
                json_str = text[start:end].strip()
                try:
                    return json.loads(json_str)
                except json.JSONDecodeError:
                    pass

        # 尝试直接解析整个文本
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试查找第一个 { 和最后一个 } 之间的内容
        start_idx = text.find("{")
        end_idx = text.rfind("}")
        if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
            try:
                return json.loads(text[start_idx:end_idx + 1])
            except json.JSONDecodeError:
                pass

        logger.warning(f"[LLM] 无法从响应中提取 JSON: {text[:200]}...")
        return None
