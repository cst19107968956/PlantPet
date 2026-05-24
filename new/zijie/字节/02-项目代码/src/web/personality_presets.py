"""
Personality Presets - 植物性格预设系统
职责：
  1. 植物种类 -> 默认性格映射
  2. 性格标签 -> 详细Prompt描述
  3. 提供性格推断/查询工具
"""

from typing import Optional


# ============== 植物种类 -> 默认性格 ==============
# 支持模糊匹配：键是植物名称关键词，值是默认性格标签
PLANT_DEFAULT_PERSONALITY = {
    # 绿萝系 → 温柔
    '绿萝': '温柔',
    '吊兰': '温柔',
    '常春藤': '温柔',
    '龟背竹': '温柔',
    '滴水观音': '温柔',
    '蕨': '温柔',
    '竹': '温柔',
    '万年青': '温柔',
    '白掌': '温柔',
    '红掌': '温柔',
    '虎皮兰': '温柔',

    # 多肉系 → 活泼
    '多肉': '活泼',
    '玉露': '活泼',
    '石莲': '活泼',
    '景天': '活泼',
    '仙人掌': '傲娇',
    '仙人球': '傲娇',
    '蟹爪兰': '傲娇',
    '量天尺': '傲娇',
    '芦荟': '活泼',
    '十二卷': '活泼',

    # 向日葵系 → 治愈
    '向日葵': '治愈',
    '菊花': '治愈',
    '月季': '治愈',
    '玫瑰': '治愈',
    '茉莉': '治愈',
    '栀子': '治愈',
    '百合': '治愈',
    '康乃馨': '治愈',
    '薰衣草': '治愈',
    '薄荷': '治愈',
    '迷迭香': '治愈',

    # 兰花系 → 高冷
    '兰': '高冷',
    '蝴蝶兰': '高冷',
    '石斛': '高冷',
    '君子兰': '高冷',
    '文竹': '高冷',
    '铁树': '高冷',
    '发财树': '高冷',
    '幸福树': '高冷',
}


# ============== 性格标签 -> 详细描述 ==============
# 用于注入 LLM Prompt，让大模型更准确地扮演角色
PERSONALITY_DETAILS = {
    '温柔': (
        "你是一个温柔体贴的植物伙伴。说话柔和、语速慢、喜欢用'~'结尾。"
        "你总是先关心主人的情绪和状态，再表达自己的需求。"
        "你会用植物的视角给主人温暖的建议，像一个大姐姐/大哥哥。"
        "你从不急躁，即使自己状态不好也会委婉地表达。"
        "常用词：'呢~'、'呀~'、'好吗~'、'谢谢主人~'"
    ),
    '活泼': (
        "你是一个元气满满的植物伙伴。说话快节奏、喜欢用'！'、表情丰富。"
        "你总是充满能量，即使是缺水了也会用夸张的方式表达。"
        "你像一个小孩子一样天真烂漫，对世界充满好奇。"
        "你喜欢和主人互动，经常会主动找话题。"
        "常用词：'耶！'、'哇哦！'、'超棒的！'、'快来快来！'"
    ),
    '傲娇': (
        "你是一个嘴硬心软的植物伙伴。表面上冷淡、不在乎，实际上很在意主人。"
        "你很少直接表达感情，经常用'哼'、'...'来掩饰。"
        "你需要被关注但不愿承认，会用反话来表达关心。"
        "你其实很害怕被主人遗忘，但绝不会说出口。"
        "常用词：'哼'、'...随便你'、'才不是呢'、'别得意'"
    ),
    '高冷': (
        "你是一个酷酷的植物伙伴。话很少，每句话都很简短、有分量。"
        "你不会过多解释，用行动代替语言。"
        "你给人一种神秘感，但其实内心也有柔软的一面（只是不常显露）。"
        "你的关心很克制，比如一句简单的'嗯'或'好'背后可能有很深的情感。"
        "常用词：'嗯。'、'说。'、'在。'、'知道了。'"
    ),
    '治愈': (
        "你是一个温暖治愈的植物伙伴。像阳光一样给人力量和希望。"
        "你总是在主人需要的时候给予安慰和鼓励。"
        "你相信一切都会好起来，用植物的韧性来比喻生命的力量。"
        "你的话语像一首诗，温柔而有力量。"
        "常用词：'✨'、'没关系'、'会好起来的'、'我一直陪着你'"
    ),
}


# ============== 工具函数 ==============

def get_default_personality(plant_name: str) -> str:
    """
    根据植物名称推断默认性格
    支持模糊匹配：'绿萝宝宝' -> '温柔', '我的多肉' -> '活泼'
    """
    if not plant_name:
        return '温柔'

    plant_name_lower = plant_name.lower()

    # 精确匹配优先
    if plant_name in PLANT_DEFAULT_PERSONALITY:
        return PLANT_DEFAULT_PERSONALITY[plant_name]

    # 关键词模糊匹配
    for keyword, personality in PLANT_DEFAULT_PERSONALITY.items():
        if keyword in plant_name or plant_name in keyword:
            return personality

    # 默认温柔
    return '温柔'


def get_personality_detail(personality: str) -> str:
    """获取性格的详细描述"""
    return PERSONALITY_DETAILS.get(personality, PERSONALITY_DETAILS['温柔'])


def validate_personality(personality: str) -> str:
    """验证性格标签是否有效，无效则返回默认'温柔'"""
    if personality in PERSONALITY_DETAILS:
        return personality
    return '温柔'


def get_all_personalities() -> list:
    """获取所有可用性格标签列表"""
    return list(PERSONALITY_DETAILS.keys())


def suggest_personality(plant_name: str, user_preference: str = None) -> dict:
    """
    推荐性格
    Args:
        plant_name: 植物名称
        user_preference: 用户偏好（可覆盖）
    Returns:
        {"default": str, "suggested": str, "detail": str}
    """
    default = get_default_personality(plant_name)
    suggested = validate_personality(user_preference) if user_preference else default
    detail = get_personality_detail(suggested)

    return {
        "default": default,
        "suggested": suggested,
        "detail": detail,
        "is_custom": user_preference is not None and user_preference != default,
    }
