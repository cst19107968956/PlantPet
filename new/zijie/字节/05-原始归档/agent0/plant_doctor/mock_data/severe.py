"""
严重问题 Mock数据 - 红蜘蛛 infestation
"""

MOCK_RESPONSE = {
    "preliminary": {
        "plant_name": "月季",
        "plant_name_en": "Rosa chinensis",
        "plant_profile": "蔷薇科灌木，喜阳光充足、通风良好环境，需定期修剪和病虫害防治",
        "symptoms": ["叶片背面有细密红点", "叶片正面出现黄斑", "叶片干枯卷曲", "有细小蛛网"],
        "severity": "严重",
        "diagnosis": "高度疑似红蜘蛛（叶螨） infestation，虫害已扩散至多片叶片",
        "causes": ["环境干燥通风差", "温度偏高", "邻近植物传染"],
        "confidence": 0.88,
        "seasonal_context": "春夏高温干燥季节为红蜘蛛高发期",
        "growth_stage": "开花期"
    },
    "need_questions": True,
    "questions": [
        {
            "id": "q1",
            "type": "single_choice",
            "question": "观察叶片背面，能看到移动的红色/黄色小点吗？",
            "options": [
                {"value": "yes", "label": "能看到", "hint": "确认是红蜘蛛，需立即处理"},
                {"value": "web_only", "label": "看不到虫子，但有蛛网", "hint": "可能是红蜘蛛后期或普通蜘蛛"},
                {"value": "no", "label": "没有", "hint": "可能是其他病害"},
                {"value": "unsure", "label": "不确定", "hint": "可用手机放大拍照观察"}
            ]
        },
        {
            "id": "q2",
            "type": "single_choice",
            "question": "最近天气如何？室内还是室外养护？",
            "options": [
                {"value": "hot_dry", "label": "高温干燥（>30°C）", "hint": "红蜘蛛最爱的环境"},
                {"value": "indoor", "label": "室内通风差", "hint": "容易滋生红蜘蛛"},
                {"value": "normal", "label": "正常温湿度", "hint": "可能是其他原因"},
                {"value": "unsure", "label": "不确定", "hint": "没关系"}
            ]
        }
    ],
    "session_id": "mock-severe-session"
}

MOCK_DIAGNOSIS = {
    "success": True,
    "image_url": "/static/uploads/mock_severe.jpg",
    "diagnosis": {
        "plant_name": "月季",
        "symptoms": ["叶片背面红蜘蛛", "叶片正面黄斑", "蛛网", "叶片卷曲"],
        "severity": "严重",
        "diagnosis": "红蜘蛛（二斑叶螨）重度 infestation",
        "causes": ["高温干燥环境", "通风不良", "邻近植物交叉传染"],
        "confidence": 0.92,
        "evidence": {
            "visual": ["叶片背面密集红色小点", "叶面黄斑", "叶间细小蛛网"],
            "qa": ["用户确认看到移动的红色小点", "用户处于高温干燥环境"]
        },
        "recommendations": ["物理冲洗", "增加湿度", "使用杀螨剂", "隔离处理"]
    },
    "persona": {
        "mood": "焦虑",
        "monologue": "主人！救命啊！我身上爬满了红色的小虫子，它们在吸我的血（汁液）！我的叶子一片片变黄、干枯，还有恶心的蛛网缠着我。我好痒、好难受...再不来救我，我就要被它们吃光了！请你快帮帮我！",
        "catchphrase": "红蜘蛛退散，月季重生"
    },
    "treatment": {
        "urgency_level": "立即",
        "steps": [
            {
                "action": "立即将植物隔离，远离其他植物至少2米",
                "reason": "红蜘蛛传染极快，需阻断传播",
                "frequency": "立即",
                "alternative": "如果没有空间，用大塑料袋罩住隔离",
                "feasibility": "立即能做"
            },
            {
                "action": "用淋浴喷头强力冲洗叶片正反面，冲掉成虫和蛛网",
                "reason": "物理清除是最快减少虫口的方法",
                "frequency": "每天1次，连续3天",
                "alternative": "如果没有淋浴喷头，用湿布逐片擦拭叶片背面",
                "feasibility": "立即能做"
            },
            {
                "action": "喷洒稀释的洗洁精水（1滴洗洁精+500ml水）或苦楝油",
                "reason": "堵塞红蜘蛛呼吸孔，环保低毒",
                "frequency": "每2天1次，连续3次",
                "alternative": "如果有条件，购买专业杀螨剂（如阿维菌素）按说明使用",
                "feasibility": "立即能做"
            },
            {
                "action": "在植物旁放置水盘或加湿器，增加环境湿度至60%以上",
                "reason": "红蜘蛛讨厌高湿环境",
                "frequency": "持续保持",
                "alternative": "每天向周围空气喷雾数次，不要直接喷花蕾",
                "feasibility": "立即能做"
            },
            {
                "action": "一周后检查叶片背面，如仍有活虫，重复以上步骤",
                "reason": "红蜘蛛繁殖周期约5-7天，需多轮清除",
                "frequency": "每周检查",
                "alternative": "如情况未好转，建议到园艺店购买专业杀螨剂",
                "feasibility": "立即能做"
            }
        ],
        "recovery_time": "3-6周，新叶长出后恢复",
        "prevention": ["高温季节每天检查叶片背面", "保持环境通风和适度湿度", "新买植物先隔离观察2周", "定期喷洒预防性苦楝油"]
    },
    "audio_url": "/static/audio/mock_severe.mp3"
}
