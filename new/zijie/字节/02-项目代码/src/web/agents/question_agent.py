"""
Question Agent - 动态追问生成Agent
职责：基于初步诊断，生成1-3个关键追问
Agent C 实现版本：接入文本大模型
"""

import os
import logging
from config import Config
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class QuestionAgent:
    """动态追问生成Agent"""

    SYSTEM_PROMPT_PATH = os.path.join(
        os.path.dirname(__file__), 'prompts', 'question_system.md'
    )

    @classmethod
    def generate(cls, preliminary: dict) -> dict:
        """
        基于初步诊断生成追问

        Args:
            preliminary: VisionAgent 的输出结果

        Returns:
            {"need_questions": bool, "questions": [...]}
        """
        # ====== 健康状态直接跳过追问 ======
        if preliminary.get('severity') == '健康':
            logger.info("[Question] 植物健康，无需追问")
            return {"need_questions": False, "questions": []}

        # 置信度较高且无明显症状时，也跳过追问
        confidence = preliminary.get('confidence', 0)
        symptoms = preliminary.get('symptoms', [])
        if confidence >= 0.75 and (not symptoms or len(symptoms) == 0):
            logger.info("[Question] 置信度高且无明显症状，跳过追问")
            return {"need_questions": False, "questions": []}

        # 置信度很高且轻微问题时，减少追问
        if confidence >= 0.85 and preliminary.get('severity') == '轻微':
            logger.info("[Question] 置信度高且症状轻微，跳过追问")
            return {"need_questions": False, "questions": []}

        # 加载 System Prompt
        system_prompt = cls._load_system_prompt()

        # 构造用户输入
        user_content = cls._build_user_prompt(preliminary)

        messages = [
            {"role": "system", "content": system_prompt or "你是一位擅长问诊的植物医生助手。"},
            {"role": "user", "content": user_content},
        ]

        # 调用 LLM
        content = LLMClient.chat_completion(
            messages=messages,
            provider=Config.TEXT_PROVIDER,
            temperature=0.3,
            max_tokens=2048,
        )

        if content is None:
            logger.warning("[Question] LLM 调用失败，使用规则生成追问")
            return cls._rule_based_questions(preliminary)

        # 解析 JSON
        result = LLMClient.extract_json(content)
        if result is None:
            logger.warning("[Question] JSON 解析失败，使用规则生成追问")
            return cls._rule_based_questions(preliminary)

        result = cls._validate_output(result)
        logger.info(f"[Question] 生成 {len(result.get('questions', []))} 个追问")
        return result

    @classmethod
    def _build_user_prompt(cls, preliminary: dict) -> str:
        """基于初步诊断构造用户 Prompt"""
        symptoms = ', '.join(preliminary.get('symptoms', []))
        return (
            f"请基于以下视觉诊断结果，判断是否需要进行追问。"
            f"如果植物健康或症状已足够明确，请直接返回 need_questions: false。\n\n"
            f"植物名称：{preliminary.get('plant_name', '未知')}\n"
            f"症状：{symptoms if symptoms else '无明显症状'}\n"
            f"初步诊断：{preliminary.get('diagnosis', '未知')}\n"
            f"严重程度：{preliminary.get('severity', '未知')}\n"
            f"可能原因：{', '.join(preliminary.get('causes', [])) if preliminary.get('causes') else '无明显病因'}\n"
            f"置信度：{preliminary.get('confidence', 0)}\n"
            f"季节背景：{preliminary.get('seasonal_context', '未知')}\n\n"
            f"请只输出 JSON 格式，不要包含任何解释性文字。"
        )

    @classmethod
    def _rule_based_questions(cls, preliminary: dict) -> dict:
        """规则兜底：基于症状类别生成标准追问"""
        symptoms_text = ' '.join(preliminary.get('symptoms', []))
        severity = preliminary.get('severity', '轻微')
        confidence = preliminary.get('confidence', 0)

        # 再次检查：健康或无明确症状时不追问
        if severity == '健康' or (not symptoms_text.strip() and confidence >= 0.6):
            return {"need_questions": False, "questions": []}

        questions = []

        # 根据症状关键词匹配追问
        if '黄' in symptoms_text or '发黄' in symptoms_text:
            questions.append({
                "id": "q1",
                "type": "single_choice",
                "question": "黄叶主要出现在哪些叶片？",
                "options": [
                    {"value": "new_leaf", "label": "新叶发黄", "hint": "可能缺微量元素"},
                    {"value": "old_leaf", "label": "老叶发黄", "hint": "可能自然老化或缺氮"},
                    {"value": "all", "label": "新老都有", "hint": "可能是系统性问题"},
                    {"value": "unsure", "label": "不确定", "hint": "没关系，继续下一步"}
                ]
            })
            questions.append({
                "id": "q2",
                "type": "single_choice",
                "question": "最近一周的浇水频率是？",
                "options": [
                    {"value": "daily", "label": "每天浇水", "hint": "频率可能过高"},
                    {"value": "every2-3", "label": "2-3天一次", "hint": "需检查土壤湿度"},
                    {"value": "weekly", "label": "一周一次或更少", "hint": "频率正常"},
                    {"value": "unsure", "label": "不确定", "hint": "建议记录浇水时间"}
                ]
            })

        elif '蔫' in symptoms_text or '萎蔫' in symptoms_text:
            questions.append({
                "id": "q1",
                "type": "single_choice",
                "question": "摸一下现在的土壤，感觉是？",
                "options": [
                    {"value": "wet", "label": "很湿/能挤出水", "hint": "可能是烂根"},
                    {"value": "damp", "label": "微湿", "hint": "湿度正常"},
                    {"value": "dry", "label": "干燥", "hint": "可能是缺水"},
                    {"value": "unsure", "label": "不确定", "hint": "没关系"}
                ]
            })
            questions.append({
                "id": "q2",
                "type": "single_choice",
                "question": "萎蔫是早上蔫晚上恢复，还是一直蔫？",
                "options": [
                    {"value": "morning", "label": "早上蔫晚上恢复", "hint": "可能是正常蒸腾"},
                    {"value": "always", "label": "一直蔫", "hint": "根系可能有问题"},
                    {"value": "unsure", "label": "没注意", "hint": "没关系"}
                ]
            })

        elif '斑点' in symptoms_text or '斑' in symptoms_text:
            questions.append({
                "id": "q1",
                "type": "single_choice",
                "question": "叶片背面有虫子、蛛网或异常吗？",
                "options": [
                    {"value": "bugs", "label": "有小虫子", "hint": "可能是虫害"},
                    {"value": "web", "label": "有蛛网", "hint": "可能是红蜘蛛"},
                    {"value": "normal", "label": "看起来正常", "hint": "可能是真菌病害"},
                    {"value": "unsure", "label": "不确定", "hint": "建议仔细查看"}
                ]
            })

        elif '掉' in symptoms_text or '落叶' in symptoms_text:
            questions.append({
                "id": "q1",
                "type": "single_choice",
                "question": "落叶状态是怎样的？",
                "options": [
                    {"value": "yellow_then_drop", "label": "先黄再掉", "hint": "可能是自然老化或缺氮"},
                    {"value": "direct_drop", "label": "直接掉", "hint": "可能是环境突变"},
                    {"value": "brown", "label": "变褐枯干后掉", "hint": "可能是病害或干旱"},
                    {"value": "unsure", "label": "不确定", "hint": "没关系"}
                ]
            })

        else:
            # 通用追问（仅在症状不明确时）
            questions.append({
                "id": "q1",
                "type": "single_choice",
                "question": "最近一周浇水频率大概是？",
                "options": [
                    {"value": "daily", "label": "每天", "hint": "可能偏多"},
                    {"value": "few_days", "label": "2-3天一次", "hint": "正常范围"},
                    {"value": "rarely", "label": "很少/忘了", "hint": "可能偏少"},
                    {"value": "unsure", "label": "不确定", "hint": "没关系"}
                ]
            })
            questions.append({
                "id": "q2",
                "type": "single_choice",
                "question": "植物摆放位置的光照情况？",
                "options": [
                    {"value": "direct", "label": "阳光直射", "hint": "可能晒伤"},
                    {"value": "bright", "label": "明亮散射光", "hint": "光照适宜"},
                    {"value": "shade", "label": "阴暗角落", "hint": "可能缺光"},
                    {"value": "unsure", "label": "不确定", "hint": "没关系"}
                ]
            })

        # 严重/危重情况追加一个追问
        if severity in ('严重', '危重') and len(questions) < 3:
            questions.append({
                "id": f"q{len(questions)+1}",
                "type": "single_choice",
                "question": "这种情况出现多久了？",
                "options": [
                    {"value": "3days", "label": "3天内", "hint": "发现较早，及时处理"},
                    {"value": "1week", "label": "1周左右", "hint": "需要尽快干预"},
                    {"value": "long", "label": "超过2周", "hint": "病情可能已扩散"},
                    {"value": "unsure", "label": "不确定", "hint": "没关系"}
                ]
            })

        return {"need_questions": len(questions) > 0, "questions": questions[:3]}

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
        if 'need_questions' not in result:
            result['need_questions'] = False
        if 'questions' not in result:
            result['questions'] = []
        # 确保每个问题都有完整字段
        for idx, q in enumerate(result.get('questions', [])):
            q.setdefault('id', f"q{idx+1}")
            q.setdefault('type', 'single_choice')
            q.setdefault('options', [])
            # 确保每个选项有 hint
            for opt in q.get('options', []):
                opt.setdefault('hint', '')
        return result
