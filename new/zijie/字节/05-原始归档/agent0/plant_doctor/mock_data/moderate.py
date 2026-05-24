"""
中等问题 Mock数据 - 绿萝浇水过多导致根部缺氧
"""

MOCK_RESPONSE = {
    "preliminary": {
        "plant_name": "绿萝",
        "plant_name_en": "Epipremnum aureum",
        "plant_profile": "天南星科藤本植物，喜半阴湿润环境，耐阴性强，忌强光直射和积水",
        "symptoms": ["叶片整体发黄", "叶柄发软", "生长停滞"],
        "severity": "中等",
        "diagnosis": "疑似浇水过多导致根部缺氧，可能伴随轻微烂根",
        "causes": ["浇水频率过高", "盆土排水不良", "盆底积水"],
        "confidence": 0.78,
        "seasonal_context": "非休眠期，不应出现大面积黄叶",
        "growth_stage": "生长期"
    },
    "need_questions": True,
    "questions": [
        {
            "id": "q1",
            "type": "single_choice",
            "question": "最近一周的浇水频率是？",
            "options": [
                {"value": "daily", "label": "每天浇水", "hint": "频率过高，很可能是烂根原因"},
                {"value": "every2-3", "label": "2-3天一次", "hint": "可能偏多，需检查土壤湿度"},
                {"value": "weekly", "label": "一周一次", "hint": "频率正常，可能是排水问题"},
                {"value": "unsure", "label": "不确定", "hint": "建议记录浇水时间"}
            ]
        },
        {
            "id": "q2",
            "type": "single_choice",
            "question": "摸一下现在的土壤，感觉是？",
            "options": [
                {"value": "wet", "label": "很湿/能挤出水", "hint": "确认积水，需要立即处理"},
                {"value": "damp", "label": "微湿", "hint": "湿度正常偏高"},
                {"value": "dry", "label": "干燥", "hint": "可能不是浇水问题"},
                {"value": "unsure", "label": "不确定", "hint": "没关系"}
            ]
        },
        {
            "id": "q3",
            "type": "single_choice",
            "question": "花盆底部有没有 drainage hole（排水孔）？",
            "options": [
                {"value": "yes", "label": "有", "hint": "排水正常，可能是浇水过多"},
                {"value": "no", "label": "没有", "hint": "很可能是积水原因"},
                {"value": "unsure", "label": "没注意", "hint": "建议翻过来检查一下"}
            ]
        }
    ],
    "session_id": "mock-moderate-session"
}

MOCK_DIAGNOSIS = {
    "success": True,
    "image_url": "/static/uploads/mock_moderate.jpg",
    "diagnosis": {
        "plant_name": "绿萝",
        "symptoms": ["叶片整体发黄", "叶柄发软", "生长停滞"],
        "severity": "中等",
        "diagnosis": "浇水过多导致根部缺氧，已出现轻度烂根",
        "causes": ["浇水频率过高（每天浇水）", "花盆无排水孔导致积水", "土壤保水性过强"],
        "confidence": 0.85,
        "evidence": {
            "visual": ["叶片整体发黄而非局部", "叶柄发软下垂", "无虫蛀痕迹"],
            "qa": ["用户每天浇水（频率过高）", "土壤很湿", "花盆无排水孔"]
        },
        "recommendations": ["立即停止浇水", "改善排水", "检查根系"]
    },
    "persona": {
        "mood": "委屈",
        "monologue": "主人...我知道你是关心我，每天都给我喝水，但是我的脚（根）已经泡在水里很久了，喘不过气来了。我的叶子黄黄的、软软的，不是因为渴，是因为'溺水'了。请你帮我把多余的水排掉，让我喘口气吧...",
        "catchphrase": "少浇一点，爱我多一点"
    },
    "treatment": {
        "urgency_level": "今天",
        "steps": [
            {
                "action": "立即停止浇水，将花盆倾斜倒掉托盘积水",
                "reason": "阻止根系继续缺氧",
                "frequency": "立即",
                "alternative": "如果没有托盘，用纸巾吸干盆底积水",
                "feasibility": "立即能做"
            },
            {
                "action": "用螺丝刀或筷子在土中戳几个深孔帮助通气",
                "reason": "增加土壤含氧量，帮助根系恢复呼吸",
                "frequency": "一次性",
                "alternative": "如果不敢动手，可将植物移到通风处吹干",
                "feasibility": "立即能做"
            },
            {
                "action": "3-5天后如果土表2cm干了，再少量浇水（100ml左右）",
                "reason": "让根系有恢复时间，避免二次伤害",
                "frequency": "土表干了再浇",
                "alternative": "如果不确定，用牙签插入土中，拔出来干了再浇",
                "feasibility": "立即能做"
            },
            {
                "action": "如有一周未好转，脱盆检查根系，剪掉发黑发软的烂根",
                "reason": "去除已坏死的根系，防止感染扩散",
                "frequency": "一次性",
                "alternative": "如果没有经验，可拍照咨询园艺店",
                "feasibility": "需要准备"
            }
        ],
        "recovery_time": "2-4周，视根系损伤程度",
        "prevention": ["土表干了再浇水，不要按日历浇", "确保花盆有排水孔", "夏季可3-5天浇一次，冬季7-10天"]
    },
    "audio_url": "/static/audio/mock_moderate.mp3"
}
