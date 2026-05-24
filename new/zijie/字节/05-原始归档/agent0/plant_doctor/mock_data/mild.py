"""
轻微问题 Mock数据 - 绿萝叶片轻微发黄（自然老化）
"""

MOCK_RESPONSE = {
    "preliminary": {
        "plant_name": "绿萝",
        "plant_name_en": "Epipremnum aureum",
        "plant_profile": "天南星科藤本植物，喜半阴湿润环境，耐阴性强，忌强光直射",
        "symptoms": ["底部老叶轻微黄化"],
        "severity": "轻微",
        "diagnosis": "底部1-2片老叶出现自然老化黄化，属于正常生理现象",
        "causes": ["自然老化", "可能缺氮"],
        "confidence": 0.85,
        "seasonal_context": "可能是正常现象，老叶更新是自然过程",
        "growth_stage": "生长期"
    },
    "need_questions": True,
    "questions": [
        {
            "id": "q1",
            "type": "single_choice",
            "question": "黄叶主要出现在哪些叶片？",
            "options": [
                {"value": "old_leaf", "label": "底部老叶", "hint": "大概率是自然老化"},
                {"value": "new_leaf", "label": "顶端新叶", "hint": "可能缺微量元素"},
                {"value": "all", "label": "新老都有", "hint": "可能是系统性问题"},
                {"value": "unsure", "label": "不确定", "hint": "没关系"}
            ]
        },
        {
            "id": "q2",
            "type": "single_choice",
            "question": "最近一个月有没有施过肥？",
            "options": [
                {"value": "yes", "label": "施过", "hint": "可能是肥害或正常代谢"},
                {"value": "no", "label": "没施过", "hint": "可能缺氮，建议补充"},
                {"value": "unsure", "label": "不记得了", "hint": "没关系"}
            ]
        }
    ],
    "session_id": "mock-mild-session"
}

MOCK_DIAGNOSIS = {
    "success": True,
    "image_url": "/static/uploads/mock_mild.jpg",
    "diagnosis": {
        "plant_name": "绿萝",
        "symptoms": ["底部老叶黄化"],
        "severity": "轻微",
        "diagnosis": "老叶自然老化 + 轻度缺氮",
        "causes": ["底部叶片自然老化", "长期未施肥导致轻度缺氮"],
        "confidence": 0.88,
        "evidence": {
            "visual": ["黄叶集中在底部", "新叶健康翠绿", "无斑点病征"],
            "qa": ["用户确认是底部老叶", "用户一个月未施肥"]
        },
        "recommendations": ["摘除完全黄化的老叶", "补充氮肥", "调整浇水频率"]
    },
    "persona": {
        "mood": "撒娇",
        "monologue": "主人～我最近下面几片老叶子黄黄的，不是生病啦，是它们在光荣退休呢。不过如果你能给我一点点营养液，我的新叶子会长得更精神哦。就一点点就好，我很乖的～",
        "catchphrase": "老叶退休，新叶加油"
    },
    "treatment": {
        "urgency_level": "本周",
        "steps": [
            {
                "action": "轻轻摘除完全黄化的老叶",
                "reason": "避免养分浪费在不可逆的老叶上",
                "frequency": "一次性",
                "alternative": "如果舍不得，可以等它自然脱落",
                "feasibility": "立即能做"
            },
            {
                "action": "浇水时加入稀释的观叶植物营养液（1:1000）",
                "reason": "补充氮元素，促进新叶生长",
                "frequency": "每2周1次，连续2个月",
                "alternative": "如果没有营养液，可用稀释的淘米水或煮鸡蛋水代替",
                "feasibility": "需要准备"
            },
            {
                "action": "检查盆土排水性，确保盆底有孔",
                "reason": "排除积水导致的根系问题",
                "frequency": "一次性检查",
                "alternative": "如果排水不好，可在盆底垫一层陶粒",
                "feasibility": "立即能做"
            }
        ],
        "recovery_time": "2-3周新叶恢复旺盛",
        "prevention": ["生长期每2-4周施一次稀薄液肥", "定期转盆保证受光均匀", "春秋可适当增加光照"]
    },
    "audio_url": "/static/audio/mock_mild.mp3"
}
