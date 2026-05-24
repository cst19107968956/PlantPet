"""
Persona Agent - 拟人化文案Agent
职责：生成植物第一人称自白 + 可执行治疗方案
Agent C 实现版本：接入文本大模型
"""

import os
import logging
from config import Config
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class PersonaAgent:
    """拟人化文案Agent"""

    SYSTEM_PROMPT_PATH = os.path.join(
        os.path.dirname(__file__), 'prompts', 'persona_system.md'
    )

    # 严重程度 -> 情绪策略映射
    MOOD_MAP = {
        '健康': '开心',
        '轻微': '撒娇',
        '中等': '委屈',
        '严重': '焦虑',
        '危重': '坦诚',
    }

    @classmethod
    def generate(cls, final_diagnosis: dict, memory_context: dict = None) -> dict:
        """
        生成拟人化文案和治疗方案

        Args:
            final_diagnosis: RefineAgent 的最终诊断
            memory_context: 可选，历史记忆上下文 {
                "time_since": "3天前",
                "history_summary": {...},
                "recent_history_prompt": "格式化后的历史记录文本"
            }

        Returns:
            {"mood", "monologue", "catchphrase", "treatment"}
        """
        severity = final_diagnosis.get('severity', '中等')
        mood = cls._get_mood(severity)

        # 加载 System Prompt
        system_prompt = cls._load_system_prompt()

        # 构造用户输入（注入历史记忆）
        user_content = cls._build_user_prompt(final_diagnosis, mood, memory_context)

        messages = [
            {"role": "system", "content": system_prompt or "你是一位才华横溢的植物文案创作者。"},
            {"role": "user", "content": user_content},
        ]

        # 调用 LLM
        content = LLMClient.chat_completion(
            messages=messages,
            provider=Config.TEXT_PROVIDER,
            temperature=0.7,
            max_tokens=2048,
        )

        if content is None:
            logger.warning("[Persona] LLM 调用失败，使用模板生成文案")
            return cls._template_based_persona(final_diagnosis, mood, memory_context)

        # 解析 JSON
        result = LLMClient.extract_json(content)
        if result is None:
            logger.warning("[Persona] JSON 解析失败，使用模板生成文案")
            return cls._template_based_persona(final_diagnosis, mood, memory_context)

        result = cls._validate_output(result)
        # 确保 mood 与 severity 一致
        result['mood'] = mood
        logger.info(f"[Persona] 文案生成完成: mood={mood}, catchphrase={result.get('catchphrase', '无')}")
        return result

    @classmethod
    def _build_user_prompt(cls, diagnosis: dict, mood: str, memory_context: dict = None) -> str:
        """构造文案生成的用户 Prompt，可选注入历史记忆"""
        lines = [
            f"请为以下植物诊断生成拟人化自白和治疗方案。",
            "",
            f"植物：{diagnosis.get('plant_name', '未知')}",
            f"诊断：{diagnosis.get('diagnosis', '未知')}",
            f"严重程度：{diagnosis.get('severity', '未知')}",
            f"症状：{', '.join(diagnosis.get('symptoms', []))}",
            f"原因：{', '.join(diagnosis.get('causes', []))}",
            f"建议：{', '.join(diagnosis.get('recommendations', []))}",
            f"指定情绪：{mood}",
        ]

        # 注入历史记忆上下文
        if memory_context:
            time_since = memory_context.get('time_since')
            recent_history = memory_context.get('recent_history_prompt', '')
            visit_count = memory_context.get('history_summary', {}).get('total_interactions', 0)

            lines.append("")
            lines.append("【记忆上下文 - 你必须在自白中自然融入这些信息】")

            if time_since:
                lines.append(f"- 主人上次来看你是：{time_since}")
                if time_since == "刚刚":
                    lines.append("  → 主人刚走不久又回来了，你可以表达惊喜或开心")
                elif "分钟" in time_since or "小时" in time_since:
                    lines.append("  → 主人今天来看过你，间隔很短，表达开心")
                elif "天" in time_since:
                    days = int(''.join(filter(str.isdigit, time_since)) or 0)
                    if days >= 7:
                        lines.append(f"  → 主人已经{time_since}没来看你了，表达想念、委屈或期盼")
                    else:
                        lines.append(f"  → 主人{time_since}来看过你，表达开心")
                elif "周" in time_since or "月" in time_since or "年" in time_since:
                    lines.append(f"  → 主人已经{time_since}没来看你了，表达深切的想念和委屈")

            if visit_count > 0:
                lines.append(f"- 主人已经和你互动过 {visit_count} 次了")
                if visit_count >= 10:
                    lines.append("  → 你们是相识已久的老朋友，语气可以更亲密、默契")

            if recent_history:
                lines.append("")
                lines.append(recent_history)
                lines.append("")
                lines.append("【记忆融入要求】")
                lines.append("1. 在自白开头自然地提及'上次见面'的时间，用第一人称")
                lines.append("2. 如果之前状态不好而现在好转了，表达开心和感谢")
                lines.append("3. 如果之前健康而现在生病了，表达'之前还好好的'的失落感")
                lines.append("4. 语气要符合指定的情绪和性格，不要机械地背诵时间")
                lines.append("5. 示例：'主人，你都有三天没来看我了...我最近叶子有点黄，好担心啊'")
                lines.append("6. 示例：'哇！主人你又来啦！今天已经是第三次来看我了，我好开心！'")

        lines.append("")
        lines.append("请只输出 JSON 格式，不要包含任何解释性文字。")

        return "\n".join(lines)

    @classmethod
    def _template_based_persona(cls, diagnosis: dict, mood: str, memory_context: dict = None) -> dict:
        """模板兜底：基于模板的文案生成，支持历史记忆"""
        plant = diagnosis.get('plant_name', '植物')
        diag = diagnosis.get('diagnosis', '不太舒服')
        severity = diagnosis.get('severity', '轻微')

        # 构建记忆前缀
        memory_prefix = ""
        if memory_context:
            time_since = memory_context.get('time_since')
            visit_count = memory_context.get('history_summary', {}).get('total_interactions', 0)

            if time_since and time_since != "刚刚":
                if "天" in time_since or "周" in time_since or "月" in time_since or "年" in time_since:
                    memory_prefix = f"主人，你都有{time_since}没来看我了... "
                elif "小时" in time_since or "分钟" in time_since:
                    memory_prefix = f"主人你又来啦！这么快又来看我了，我好开心！ "
            elif time_since == "刚刚":
                memory_prefix = "主人你怎么刚走又回来了呀？是放心不下我吗？ "

            if visit_count >= 5 and not memory_prefix:
                memory_prefix = "主人，你又来看我啦！每一次你来我都特别开心。 "

        templates = {
            '健康': {
                'monologue': f"{memory_prefix}主人！我在你家住得好舒服呀，每天晒着柔柔的光，喝着刚刚好的水。谢谢你这么细心照顾我，我会继续努力长大的！",
                'catchphrase': f"{plant}开心，家里常青",
                'urgency': '本周',
            },
            '轻微': {
                'monologue': f"{memory_prefix}主人～我最近下面几片老叶子黄黄的，不是生病啦，是它们在光荣退休呢。不过如果你能给我一点点营养液，我的新叶子会长得更精神哦。",
                'catchphrase': f"老叶退休，新叶加油",
                'urgency': '本周',
            },
            '中等': {
                'monologue': f"{memory_prefix}主人...我感觉不太舒服，叶子有点黄、有点软。可能是最近水太多了，我的脚一直泡在水里，喘不过气来。请你帮我检查一下，让我透透气吧...",
                'catchphrase': f"少浇一点，爱我多一点",
                'urgency': '今天',
            },
            '严重': {
                'monologue': f"{memory_prefix}主人！救命啊！我身上有好多小虫子在咬我，叶子一片片变黄干枯。我好难受...请你快帮帮我，再不来救我我就要被吃光了！",
                'catchphrase': f"虫害退散，{plant}重生",
                'urgency': '立即',
            },
            '危重': {
                'monologue': f"{memory_prefix}主人...我的下半身已经坏死了，黑色的病在往上爬。我知道这很难接受，但请你不要放弃我——我的头顶还有健康的叶片。请你用干净的小刀，把我健康的头切下来，让我以另一种方式重生吧。",
                'catchphrase': f"砍头不是结束，是新生",
                'urgency': '立即',
            },
        }

        tmpl = templates.get(severity, templates['轻微'])

        treatment = {
            "urgency_level": tmpl['urgency'],
            "steps": [
                {
                    "action": "检查植物当前状态并拍照记录",
                    "reason": "建立基准，便于后续对比恢复情况",
                    "frequency": "一次性",
                    "alternative": "如果不方便拍照，可以用文字记录当前症状",
                    "feasibility": "立即能做"
                },
                {
                    "action": "根据诊断调整养护方式",
                    "reason": f"针对性解决{diag}",
                    "frequency": "持续",
                    "alternative": "如果不确定怎么调整，可咨询附近园艺店",
                    "feasibility": "立即能做"
                }
            ],
            "recovery_time": "视具体情况，通常2-4周",
            "prevention": ["定期检查叶片正反面", "保持适宜的光照和通风", "遵循见干见湿原则浇水"]
        }

        # 根据严重程度调整步骤
        if severity == '危重':
            treatment['steps'].insert(0, {
                "action": "立即将健康部分与病变部分分离",
                "reason": "阻止病情继续扩散",
                "frequency": "立即",
                "alternative": "如果没有工具，可用手轻轻掰开",
                "feasibility": "立即能做"
            })

        return {
            "mood": mood,
            "monologue": tmpl['monologue'],
            "catchphrase": tmpl['catchphrase'],
            "treatment": treatment
        }

    @classmethod
    def _get_mood(cls, severity: str) -> str:
        """根据严重程度获取情绪标签"""
        return cls.MOOD_MAP.get(severity, '委屈')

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
        result.setdefault('mood', '委屈')
        result.setdefault('monologue', '主人，我不太舒服...')
        result.setdefault('catchphrase', '救救植物')
        if 'treatment' not in result:
            result['treatment'] = {
                'urgency_level': '今天',
                'steps': [],
                'recovery_time': '待定',
                'prevention': []
            }
        # 确保 treatment 字段完整
        treatment = result['treatment']
        treatment.setdefault('urgency_level', '今天')
        treatment.setdefault('steps', [])
        treatment.setdefault('recovery_time', '待定')
        treatment.setdefault('prevention', [])
        # 确保 steps 字段完整
        for step in treatment.get('steps', []):
            step.setdefault('action', '')
            step.setdefault('reason', '')
            step.setdefault('frequency', '')
            step.setdefault('alternative', '')
            step.setdefault('feasibility', '立即能做')
        return result
