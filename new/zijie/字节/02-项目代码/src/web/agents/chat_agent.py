"""
Chat Agent - 自由对话Agent
职责：处理用户与植物精灵的自由对话，由大模型驱动角色扮演
"""

import os
import logging
from typing import Optional, List, Dict, Any

from config import Config
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class ChatAgent:
    """自由对话Agent - 让植物精灵真正'活'起来"""

    SYSTEM_PROMPT_PATH = os.path.join(
        os.path.dirname(__file__), 'prompts', 'chat_system.md'
    )

    # 状态 -> 描述映射（与 5 状态系统对齐）
    STATUS_DESC = {
        'happy':   '健康开心',
        'thirsty': '口渴缺水',
        'sick':    '不舒服',
        'sleep':   '困倦',
        'dying':   '状态危急',
    }

    @classmethod
    def chat(
        cls,
        user_message: str,
        pet_name: str,
        plant_name: str,
        personality: str,
        personality_detail: str,
        status: str,
        mood: str,
        memory_context: dict = None,
        conversation_history: List[Dict[str, str]] = None,
    ) -> dict:
        """
        与植物精灵进行自由对话

        Args:
            user_message: 用户发送的消息
            pet_name: 精灵名字
            plant_name: 植物种类名
            personality: 性格标签
            personality_detail: 性格详细描述
            status: 当前状态(happy/thirsty/sick/sleep/dying)
            mood: 当前情绪
            memory_context: 记忆上下文
            conversation_history: 最近对话历史 [{role, content}, ...]

        Returns:
            {"reply": str, "mood": str, "action": str}
        """
        system_prompt = cls._build_system_prompt(
            pet_name=pet_name,
            plant_name=plant_name,
            personality=personality,
            personality_detail=personality_detail,
            status=status,
            mood=mood,
            memory_context=memory_context,
        )

        messages = [{"role": "system", "content": system_prompt}]

        # 注入对话历史（最近10轮）
        if conversation_history:
            for msg in conversation_history[-10:]:
                messages.append({
                    "role": msg.get("role", "user"),
                    "content": msg.get("content", ""),
                })

        # 当前用户消息
        messages.append({"role": "user", "content": user_message})

        # 调用 LLM
        content = LLMClient.chat_completion(
            messages=messages,
            provider=Config.TEXT_PROVIDER,
            temperature=0.8,  # 对话需要更多创意
            max_tokens=512,   # 回复很短，不需要太多token
        )

        if content is None:
            logger.warning("[ChatAgent] LLM 调用失败，使用模板回复")
            return cls._template_reply(
                user_message, pet_name, personality, status, mood, memory_context
            )

        result = LLMClient.extract_json(content)
        if result is None:
            logger.warning("[ChatAgent] JSON 解析失败，使用模板回复")
            return cls._template_reply(
                user_message, pet_name, personality, status, mood, memory_context
            )

        return cls._validate_output(result, mood)

    @classmethod
    def _build_system_prompt(
        cls,
        pet_name: str,
        plant_name: str,
        personality: str,
        personality_detail: str,
        status: str,
        mood: str,
        memory_context: dict = None,
    ) -> str:
        """构建系统 Prompt"""
        status_desc = cls.STATUS_DESC.get(status, '状态未知')

        # 读取模板
        template = ""
        if os.path.exists(cls.SYSTEM_PROMPT_PATH):
            with open(cls.SYSTEM_PROMPT_PATH, 'r', encoding='utf-8') as f:
                template = f.read()

        # 填充变量（使用 replace 避免 JSON 中的 {} 被误解析为 format 字段）
        prompt = template.replace('{pet_name}', pet_name or '小植物')
        prompt = prompt.replace('{plant_name}', plant_name or '植物')
        prompt = prompt.replace('{personality}', personality or '温柔')
        prompt = prompt.replace('{personality_detail}', personality_detail or '一个温柔体贴的植物伙伴')
        prompt = prompt.replace('{status}', status or 'happy')
        prompt = prompt.replace('{status_desc}', status_desc)
        prompt = prompt.replace('{mood}', mood or '开心')

        # 注入记忆上下文
        if memory_context:
            time_since = memory_context.get('time_since')
            history_summary = memory_context.get('history_summary', {})
            recent_history = memory_context.get('recent_history_prompt', '')
            visit_count = history_summary.get('total_interactions', 0)
            care_summary = memory_context.get('care_summary', '')
            emotional_bond = memory_context.get('emotional_bond', '')

            memory_lines = ["\n## 你的记忆\n"]

            if time_since:
                memory_lines.append(f"- 主人上次来看你是：{time_since}")

            if visit_count > 0:
                memory_lines.append(f"- 你们已经互动过 {visit_count} 次了")
                if visit_count >= 10:
                    memory_lines.append("- 你们是相识已久的老朋友，根已经扎得很深了")
                elif visit_count >= 5:
                    memory_lines.append("- 你们已经是熟悉的朋友了")

            if emotional_bond:
                memory_lines.append(f"\n## 你们的羁绊\n{emotional_bond}")

            if care_summary:
                memory_lines.append(f"\n## 主人的养护记录\n{care_summary}")

            if recent_history:
                memory_lines.append("\n## 最近的互动")
                memory_lines.append(recent_history)

            memory_lines.append("\n## 记忆融入要求")
            memory_lines.append("- 自然地在对话中提及之前的经历，像回忆一样温柔地提起")
            memory_lines.append("- 如果主人很久没来了，用植物的方式表达想念（比如叶子朝向门口、根系思念土壤）")
            memory_lines.append("- 如果主人刚来过，表达开心和惊喜，像见到阳光一样")
            memory_lines.append("- 记得主人为你做过的养护，适时表达感谢")
            memory_lines.append("- 提及记忆时要用植物的比喻，不要像背日记")

            prompt += "\n" + "\n".join(memory_lines)

        return prompt

    @classmethod
    def _template_reply(
        cls,
        user_message: str,
        pet_name: str,
        personality: str,
        status: str,
        mood: str,
        memory_context: dict = None,
    ) -> dict:
        """LLM 失败时的模板兜底回复"""
        time_since = (memory_context or {}).get('time_since') if memory_context else None
        memory_prefix = ""
        if time_since and time_since != "刚刚":
            if any(unit in time_since for unit in ['天', '周', '月', '年']):
                memory_prefix = f"主人你都有{time_since}没来看我了..."
            elif any(unit in time_since for unit in ['小时', '分钟']):
                memory_prefix = "主人你又来啦！"

        # 根据性格生成简单回复
        templates = {
            '温柔': [
                f"{memory_prefix}主人说什么我都听着呢~",
                f"{memory_prefix}今天也想和主人多待一会儿~",
                "我在呢~ 主人想聊什么？",
            ],
            '活泼': [
                f"{memory_prefix}哈喽哈喽！主人想我了吗！",
                f"{memory_prefix}耶！主人来找我玩啦！",
                "我在我在！有什么好玩的事吗！",
            ],
            '傲娇': [
                f"{memory_prefix}...哼，你还知道来啊。",
                f"{memory_prefix}随便你说什么，我听着就是了。",
                "...有事快说。",
            ],
            '高冷': [
                f"{memory_prefix}说。",
                f"{memory_prefix}我在。",
                "嗯。",
            ],
            '治愈': [
                f"{memory_prefix}不管发生什么，我都在这里陪着你✨",
                f"{memory_prefix}能见到主人，今天又是美好的一天✨",
                "我在呢✨ 需要我倾听吗？",
            ],
        }

        p = personality or '温柔'
        bucket = templates.get(p, templates['温柔'])
        import random
        reply = random.choice(bucket)

        return {
            "reply": reply,
            "mood": mood or '开心',
            "action": '',
        }

    @classmethod
    def _validate_output(cls, result: dict, default_mood: str) -> dict:
        """验证并补全输出"""
        if not isinstance(result, dict):
            result = {}
        result.setdefault('reply', '...主人，我在听。')
        result.setdefault('mood', default_mood or '开心')
        result.setdefault('action', '')
        # 清理 reply
        reply = result['reply'].strip()
        # 移除可能的角色崩坏前缀
        bad_prefixes = ['作为', '我是AI', '我是一个人工智能', '我不能', '抱歉，我']
        for bad in bad_prefixes:
            if reply.startswith(bad):
                reply = '...' + reply[len(bad):]
        result['reply'] = reply[:200]  # 硬性限制长度
        return result
