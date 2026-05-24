"""
LLM Client - 统一大模型调用封装
职责：封装 OpenAI 兼容格式的 API 调用，提供重试、超时、错误降级机制
支持：Gemini、字节方舟、OpenAI 等任何 OpenAI 兼容接口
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
    def _prepare_messages(cls, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        预处理消息列表，处理 Gemini 兼容性问题
        
        某些 Gemini 中转站不支持 role="system"，需要将 system prompt
        合并到第一条 user message 中。
        """
        if not Config.GEMINI_MERGE_SYSTEM_PROMPT:
            return messages

        system_content = None
        other_messages = []

        for msg in messages:
            if msg.get("role") == "system":
                system_content = msg.get("content", "")
            else:
                other_messages.append(msg)

        if system_content and other_messages:
            # 将 system prompt 合并到第一条 user message 前面
            first_msg = other_messages[0]
            if first_msg.get("role") == "user":
                original_content = first_msg.get("content", "")
                # 处理多模态 content（列表格式）
                if isinstance(original_content, list):
                    # 在列表开头插入 system 文本
                    new_content = [
                        {"type": "text", "text": f"[System Instructions]\n{system_content}\n"}
                    ] + original_content
                    first_msg["content"] = new_content
                else:
                    # 普通文本 content
                    first_msg["content"] = f"[System Instructions]\n{system_content}\n\n[User Message]\n{original_content}"

        return other_messages

    @classmethod
    def chat_completion(
        cls,
        messages: List[Dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 2048,
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
        provider: Optional[str] = None,
    ) -> Optional[str]:
        """
        调用文本大模型，返回生成的文本内容
        """
        cfg = Config.get_llm_config(provider=provider, is_vision=False)
        model = model or cfg['model']
        if not model:
            logger.warning("[LLM] 未配置模型 ID，跳过调用")
            return None

        timeout = timeout or Config.LLM_TIMEOUT
        max_retries = max_retries if max_retries is not None else Config.LLM_MAX_RETRIES

        # 预处理消息（Gemini 兼容性）
        messages = cls._prepare_messages(messages)

        url = f"{cfg['base_url']}/chat/completions"
        headers = {
            "Authorization": f"Bearer {cfg['api_key']}",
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
                logger.info(f"[LLM] 请求 attempt={attempt+1}/{max_retries+1} model={model} url={url}")
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout, verify=Config.LLM_VERIFY_SSL, allow_redirects=False)
                
                # 检测重定向（http -> https 等）
                if resp.status_code in (301, 302, 307, 308):
                    location = resp.headers.get('Location', '')
                    logger.error(f"[LLM] 收到 {resp.status_code} 重定向到 {location}，请将 LLM_BASE_URL 改为 https 协议")
                    return None
                
                # 记录响应状态
                if resp.status_code != 200:
                    logger.warning(f"[LLM] HTTP {resp.status_code}: {resp.text[:500]}")
                    # 对常见错误给出诊断提示
                    if resp.status_code == 401:
                        logger.error("[LLM] 诊断: 401 未授权 — API Key 无效或已过期，请检查 .env 中的 API_KEY")
                    elif resp.status_code == 404:
                        logger.error("[LLM] 诊断: 404 未找到 — 请检查 base_url 是否正确（是否缺少 /v1 后缀）以及模型名称是否正确")
                    elif resp.status_code == 429:
                        logger.error("[LLM] 诊断: 429 限流 — 请求过于频繁，请稍后重试或降低并发")
                    elif resp.status_code >= 500:
                        logger.error("[LLM] 诊断: 服务端错误 — 中转站或上游服务异常，请稍后重试")
                
                resp.raise_for_status()
                data = resp.json()
                # 兼容不同返回格式（某些中转站可能用 data.choices 或 data.output）
                choices = data.get("choices") or data.get("output", {}).get("choices", [])
                if not choices:
                    logger.error(f"[LLM] 响应中无 choices 字段: {str(data)[:300]}")
                    return None
                content = choices[0].get("message", {}).get("content", "")
                if not content:
                    # 某些中转站可能把内容放在不同字段
                    content = choices[0].get("text", "") or choices[0].get("delta", {}).get("content", "")
                logger.info(f"[LLM] 请求成功，生成 {len(content)} 字符")
                return content
            except requests.exceptions.Timeout:
                last_error = "timeout"
                logger.warning(f"[LLM] 请求超时 (attempt {attempt+1})")
            except requests.exceptions.HTTPError as e:
                last_error = f"http_error:{e.response.status_code}"
                logger.warning(f"[LLM] HTTP 错误 (attempt {attempt+1}): {e.response.status_code} {e.response.text[:500]}")
            except Exception as e:
                last_error = f"exception:{type(e).__name__}"
                logger.warning(f"[LLM] 请求异常 (attempt {attempt+1}): {e}")
                # 打印请求体摘要用于调试（隐藏图片 base64 数据）
                debug_payload = json.loads(json.dumps(payload))
                for msg in debug_payload.get("messages", []):
                    content = msg.get("content")
                    if isinstance(content, list):
                        for item in content:
                            if item.get("type") == "image_url" and isinstance(item.get("image_url"), dict):
                                url = item["image_url"].get("url", "")
                                if url.startswith("data:"):
                                    item["image_url"]["url"] = f"data:image/jpeg;base64,...({len(url)} chars)"
                logger.debug(f"[LLM] 调试请求体: {json.dumps(debug_payload, ensure_ascii=False, indent=2)[:2000]}")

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
        provider: Optional[str] = None,
    ) -> Optional[str]:
        """
        调用视觉大模型（支持图片输入）
        使用 OpenAI 兼容格式：content 中嵌入 image_url 类型
        """
        cfg = Config.get_llm_config(provider=provider, is_vision=True)
        model = model or cfg['model']
        if not model:
            logger.warning("[LLM-Vision] 未配置视觉模型 ID，跳过调用")
            return None

        timeout = timeout or Config.LLM_TIMEOUT
        max_retries = max_retries if max_retries is not None else Config.LLM_MAX_RETRIES

        # 预处理消息（Gemini 兼容性）
        messages = cls._prepare_messages(messages)

        url = f"{cfg['base_url']}/chat/completions"
        headers = {
            "Authorization": f"Bearer {cfg['api_key']}",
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
                logger.info(f"[LLM-Vision] 请求 attempt={attempt+1}/{max_retries+1} model={model} url={url}")
                resp = requests.post(url, headers=headers, json=payload, timeout=timeout, verify=Config.LLM_VERIFY_SSL, allow_redirects=False)
                
                # 检测重定向（http -> https 等）
                if resp.status_code in (301, 302, 307, 308):
                    location = resp.headers.get('Location', '')
                    logger.error(f"[LLM-Vision] 收到 {resp.status_code} 重定向到 {location}，请将 LLM_BASE_URL 改为 https 协议")
                    return None
                
                if resp.status_code != 200:
                    logger.warning(f"[LLM-Vision] HTTP {resp.status_code}: {resp.text[:500]}")
                    if resp.status_code == 401:
                        logger.error("[LLM-Vision] 诊断: 401 未授权 — API Key 无效或已过期")
                    elif resp.status_code == 404:
                        logger.error("[LLM-Vision] 诊断: 404 未找到 — 请检查 base_url 和模型名称是否正确")
                    elif resp.status_code == 429:
                        logger.error("[LLM-Vision] 诊断: 429 限流 — 请求过于频繁")
                    elif resp.status_code >= 500:
                        logger.error("[LLM-Vision] 诊断: 服务端错误 — 中转站或上游服务异常")
                
                resp.raise_for_status()
                data = resp.json()
                # 兼容不同返回格式
                choices = data.get("choices") or data.get("output", {}).get("choices", [])
                if not choices:
                    logger.error(f"[LLM-Vision] 响应中无 choices 字段: {str(data)[:300]}")
                    return None
                content = choices[0].get("message", {}).get("content", "")
                if not content:
                    content = choices[0].get("text", "") or choices[0].get("delta", {}).get("content", "")
                logger.info(f"[LLM-Vision] 请求成功，生成 {len(content)} 字符")
                return content
            except requests.exceptions.Timeout:
                last_error = "timeout"
                logger.warning(f"[LLM-Vision] 请求超时 (attempt {attempt+1})")
            except requests.exceptions.HTTPError as e:
                last_error = f"http_error:{e.response.status_code}"
                logger.warning(f"[LLM-Vision] HTTP 错误 (attempt {attempt+1}): {e.response.status_code} {e.response.text[:500]}")
            except Exception as e:
                last_error = f"exception:{type(e).__name__}"
                logger.warning(f"[LLM-Vision] 请求异常 (attempt {attempt+1}): {e}")
                # 打印请求体摘要用于调试（隐藏图片 base64 数据）
                debug_payload = json.loads(json.dumps(payload))
                for msg in debug_payload.get("messages", []):
                    content = msg.get("content")
                    if isinstance(content, list):
                        for item in content:
                            if item.get("type") == "image_url" and isinstance(item.get("image_url"), dict):
                                url = item["image_url"].get("url", "")
                                if url.startswith("data:"):
                                    item["image_url"]["url"] = f"data:image/jpeg;base64,...({len(url)} chars)"
                logger.debug(f"[LLM-Vision] 调试请求体: {json.dumps(debug_payload, ensure_ascii=False, indent=2)[:2000]}")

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
