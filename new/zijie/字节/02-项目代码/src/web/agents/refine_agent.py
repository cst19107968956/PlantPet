"""
Refine Agent - 融合诊断Agent
职责：融合视觉诊断 + 用户回答，生成最终精准诊断
Agent C 实现版本：接入文本大模型
"""

import os
import logging
from config import Config
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class RefineAgent:
    """融合诊断Agent"""

    SYSTEM_PROMPT_PATH = os.path.join(
        os.path.dirname(__file__), 'prompts', 'refine_system.md'
    )

    @classmethod
    def refine(cls, preliminary: dict, answers: dict) -> dict:
        """
        融合视觉诊断和用户回答，生成最终诊断

        Args:
            preliminary: VisionAgent 的初步诊断
            answers: 用户回答 {q1: 'value', q2: 'value'}

        Returns:
            最终诊断字典
        """
        # ====== 如果视觉诊断显示健康，优先保持健康判定 ======
        if preliminary.get('severity') == '健康':
            logger.info("[Refine] 视觉诊断显示健康，优先保持健康判定")
            return cls._healthy_refine(preliminary, answers)

        # 加载 System Prompt
        system_prompt = cls._load_system_prompt()

        # 构造用户输入
        user_content = cls._build_user_prompt(preliminary, answers)

        messages = [
            {"role": "system", "content": system_prompt or "你是一位资深的植物病理学专家。"},
            {"role": "user", "content": user_content},
        ]

        # 调用 LLM
        content = LLMClient.chat_completion(
            messages=messages,
            provider=Config.TEXT_PROVIDER,
            temperature=0.2,
            max_tokens=2048,
        )

        if content is None:
            logger.warning("[Refine] LLM 调用失败，基于规则融合诊断")
            return cls._rule_based_refine(preliminary, answers)

        # 解析 JSON
        result = LLMClient.extract_json(content)
        if result is None:
            logger.warning("[Refine] JSON 解析失败，基于规则融合诊断")
            return cls._rule_based_refine(preliminary, answers)

        result = cls._validate_output(result)
        logger.info(f"[Refine] 融合诊断完成: {result.get('diagnosis', '未知')[:30]}...")
        return result

    @classmethod
    def _build_user_prompt(cls, preliminary: dict, answers: dict) -> str:
        """构造融合诊断的用户 Prompt"""
        # 将 answers 转为可读文本
        answer_lines = []
        for k, v in answers.items():
            answer_lines.append(f"  {k}: {v}")
        answers_text = '\n'.join(answer_lines) if answer_lines else "  （无回答）"

        return (
            f"请融合以下视觉诊断和用户回答，生成最终精准诊断。\n"
            f"**重要：视觉证据（照片）是主要依据，用户回答仅作参考。"
            f"如果用户回答与视觉证据矛盾，优先采信视觉证据，不可仅凭用户回答否定清晰的健康视觉证据。**\n\n"
            f"【视觉诊断结果】\n"
            f"植物：{preliminary.get('plant_name', '未知')}\n"
            f"症状：{', '.join(preliminary.get('symptoms', [])) if preliminary.get('symptoms') else '无明显症状'}\n"
            f"初步诊断：{preliminary.get('diagnosis', '未知')}\n"
            f"严重程度：{preliminary.get('severity', '未知')}\n"
            f"可能原因：{', '.join(preliminary.get('causes', [])) if preliminary.get('causes') else '无明显病因'}\n"
            f"置信度：{preliminary.get('confidence', 0)}\n"
            f"季节背景：{preliminary.get('seasonal_context', '未知')}\n\n"
            f"【用户回答】\n{answers_text}\n\n"
            f"请只输出 JSON 格式，不要包含任何解释性文字。"
        )

    @classmethod
    def _healthy_refine(cls, preliminary: dict, answers: dict) -> dict:
        """健康植物的融合诊断：保持健康状况，仅给出预防建议"""
        # 从用户回答中提取可能的养护信息，用于生成预防建议
        answers_text = ' '.join(str(v).lower() for v in answers.values())
        recommendations = ["继续保持当前的养护方式", "定期观察叶片状态有无变化"]

        # 根据用户回答，给出温和的预防建议（不改变健康诊断）
        if 'daily' in answers_text or '每天' in answers_text:
            recommendations.append("注意浇水频率，土壤表面干燥后再浇水，避免积水")
        if 'rarely' in answers_text or '很少' in answers_text or '忘了' in answers_text:
            recommendations.append("建议建立浇水提醒，避免长期干旱")
        if 'shade' in answers_text or '阴暗' in answers_text:
            recommendations.append("可考虑将植物移至明亮散射光处，促进更好生长")
        if 'direct' in answers_text or '直射' in answers_text:
            recommendations.append("夏季避免强光直射，可适当遮阴")

        return {
            "plant_name": preliminary.get('plant_name', '未知'),
            "symptoms": [],
            "severity": "健康",
            "diagnosis": preliminary.get('diagnosis', '该植物目前健康状况良好'),
            "causes": [],
            "confidence": preliminary.get('confidence', 0.85),
            "evidence": {
                "visual": ["视觉诊断：植物叶片翠绿、无明显病虫害痕迹"],
                "qa": [f"用户回答：{k}={v}" for k, v in answers.items()]
            },
            "recommendations": recommendations
        }

    @classmethod
    def _rule_based_refine(cls, preliminary: dict, answers: dict) -> dict:
        """规则兜底：基于视觉证据为主，用户回答为辅的融合诊断"""
        # 如果视觉诊断显示健康，直接返回健康结果
        if preliminary.get('severity') == '健康':
            return cls._healthy_refine(preliminary, answers)

        result = {
            "plant_name": preliminary.get('plant_name', '未知'),
            "symptoms": preliminary.get('symptoms', []),
            "severity": preliminary.get('severity', '轻微'),
            "diagnosis": preliminary.get('diagnosis', '未知'),
            "causes": preliminary.get('causes', []),
            "confidence": preliminary.get('confidence', 0.5),
            "evidence": {
                "visual": [f"视觉：{preliminary.get('diagnosis', '未知')}"],
                "qa": [f"用户回答：{k}={v}" for k, v in answers.items()]
            },
            "recommendations": ["继续观察植物状态", "按治疗方案执行"]
        }

        # 只有在视觉诊断已显示问题的前提下，才用用户回答做补充验证
        severity = preliminary.get('severity', '轻微')
        symptoms_text = ' '.join(preliminary.get('symptoms', []))
        answers_text = ' '.join(str(v) for v in answers.values()).lower()

        # 浇水相关修正（需视觉症状支持）
        if '湿' in answers_text or 'wet' in answers_text or 'daily' in answers_text:
            if '蔫' in symptoms_text or '黄' in symptoms_text:
                result['diagnosis'] = "浇水过多导致根部缺氧，可能伴随烂根"
                result['causes'] = ["浇水频率过高", "土壤排水不良"]
                result['severity'] = '中等' if severity == '轻微' else severity
                result['confidence'] = min(0.85, result['confidence'] + 0.05)
                result['evidence']['qa'].append("用户确认土壤很湿或浇水频繁")

        if '干' in answers_text or 'dry' in answers_text or 'rarely' in answers_text:
            if '蔫' in symptoms_text:
                result['diagnosis'] = "长期缺水导致叶片萎蔫"
                result['causes'] = ["浇水不足", "环境过于干燥"]
                result['confidence'] = min(0.85, result['confidence'] + 0.05)
                result['evidence']['qa'].append("用户确认土壤干燥或很少浇水")

        # 老叶自然老化（视觉+问答一致时确认）
        if 'old_leaf' in answers_text or '底部老叶' in answers_text:
            if '黄' in symptoms_text:
                result['diagnosis'] = "老叶自然老化，属于正常生理现象"
                result['severity'] = '轻微'
                result['confidence'] = 0.88
                result['evidence']['qa'].append("用户确认黄叶集中在底部老叶")

        # 红蜘蛛确认（需视觉症状支持）
        if 'yes' in answers_text and ('红蜘蛛' in symptoms_text or '蜘蛛' in symptoms_text):
            result['diagnosis'] = "确认红蜘蛛（叶螨） infestation"
            result['severity'] = '严重'
            result['confidence'] = 0.92
            result['evidence']['qa'].append("用户确认看到红色小虫")

        return result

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
        required = ['plant_name', 'symptoms', 'severity', 'diagnosis', 'causes', 'confidence', 'evidence']
        for field in required:
            if field not in result:
                if field == 'confidence':
                    result[field] = 0.5
                elif field == 'evidence':
                    result[field] = {"visual": [], "qa": []}
                elif field in ('symptoms', 'causes'):
                    result[field] = []
                else:
                    result[field] = "待补充"
        # evidence 结构补全
        if 'evidence' in result:
            if not isinstance(result['evidence'], dict):
                result['evidence'] = {"visual": [], "qa": []}
            result['evidence'].setdefault('visual', [])
            result['evidence'].setdefault('qa', [])
        if 'recommendations' not in result:
            result['recommendations'] = []
        return result
