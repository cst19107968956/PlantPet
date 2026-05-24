"""
危重状态 Mock数据 - 多肉植物严重黑腐
"""

MOCK_RESPONSE = {
    "preliminary": {
        "plant_name": "拟石莲属多肉",
        "plant_name_en": "Echeveria spp.",
        "plant_profile": "景天科多肉植物，喜阳光干燥环境，极耐旱，怕积水和高温高湿",
        "symptoms": ["茎基部发黑发软", "叶片大量化水脱落", "有异味", "植株倒伏"],
        "severity": "危重",
        "diagnosis": "严重黑腐病（真菌感染），茎基部已坏死，病情危急",
        "causes": ["高温高湿环境", "浇水后暴晒", "土壤不透气", "真菌感染"],
        "confidence": 0.90,
        "seasonal_context": "夏季高温期为黑腐高发季节",
        "growth_stage": "成熟期"
    },
    "need_questions": True,
    "questions": [
        {
            "id": "q1",
            "type": "single_choice",
            "question": "发黑的部分是硬还是软？按压有没有出水或异味？",
            "options": [
                {"value": "soft_smell", "label": "软烂，有异味", "hint": "确认黑腐，需紧急处理"},
                {"value": "soft", "label": "软但无异味", "hint": "可能是烂根，还有救"},
                {"value": "hard", "label": "硬的", "hint": "可能是木质化，不一定是病"},
                {"value": "unsure", "label": "不确定", "hint": "用牙签戳一下感受质地"}
            ]
        },
        {
            "id": "q2",
            "type": "single_choice",
            "question": "顶部叶片和生长点看起来还健康吗？",
            "options": [
                {"value": "healthy_top", "label": "顶部还健康", "hint": "可以尝试砍头抢救"},
                {"value": "all_bad", "label": "整株都不行了", "hint": "可能无法挽救"},
                {"value": "unsure", "label": "不确定", "hint": "仔细观察最中心的新叶"}
            ]
        }
    ],
    "session_id": "mock-critical-session"
}

MOCK_DIAGNOSIS = {
    "success": True,
    "image_url": "/static/uploads/mock_critical.jpg",
    "diagnosis": {
        "plant_name": "拟石莲属多肉",
        "symptoms": ["茎基部黑腐", "叶片化水", "异味", "倒伏"],
        "severity": "危重",
        "diagnosis": "黑腐病（镰刀菌感染）晚期，茎基部已坏死",
        "causes": ["夏季高温高湿", "浇水后暴晒", "土壤排水差", "伤口感染真菌"],
        "confidence": 0.93,
        "evidence": {
            "visual": ["茎基部明显发黑", "叶片透明化水", "植株倒伏"],
            "qa": ["用户确认发黑部分软烂有异味", "用户确认顶部叶片还健康"]
        },
        "recommendations": ["立即砍头", "丢弃感染部分", "重新扦插"]
    },
    "persona": {
        "mood": "坦诚",
        "monologue": "主人...我的下半身已经坏死了，黑色的病在往上爬。我知道这很难接受，但请你不要放弃我——我的头顶还有健康的叶片，那是我的生命之火。请你用干净的小刀，把我健康的头切下来，让我以另一种方式重生吧。谢谢你这段时间的照顾...",
        "catchphrase": "砍头不是结束，是新生"
    },
    "treatment": {
        "urgency_level": "立即",
        "steps": [
            {
                "action": "用酒精消毒的锋利小刀，在健康部位上方1cm处切断茎干",
                "reason": "去除所有感染部分，保留健康组织",
                "frequency": "一次性",
                "alternative": "如果没有小刀，用干净的线勒断（不推荐但可应急）",
                "feasibility": "立即能做"
            },
            {
                "action": "切口涂抹多菌灵粉或肉桂粉，静置阴凉通风处7天晾干伤口",
                "reason": "防止切口二次感染，促进愈合",
                "frequency": "7天不碰水",
                "alternative": "如果没有多菌灵，放在通风处自然晾干也可以",
                "feasibility": "需要准备"
            },
            {
                "action": "晾干后种入干燥的新土（多肉专用土或泥炭:颗粒=3:7）",
                "reason": "新土无病菌，颗粒土透气防积水",
                "frequency": "上盆后一周内不浇水",
                "alternative": "如果没有专用土，用沙子+园土混合也可以",
                "feasibility": "需要准备"
            },
            {
                "action": "一周后沿盆边少量给水（20ml），之后干透浇透",
                "reason": "诱导发根，同时避免烂根",
                "frequency": "干透浇透",
                "alternative": "如果不敢浇水，可喷雾保持微湿诱导发根",
                "feasibility": "立即能做"
            }
        ],
        "recovery_time": "2-4周生根，3个月恢复状态",
        "prevention": ["夏季减少浇水，选择凉爽傍晚浇水", "避免浇水后暴晒", "使用透气性好的颗粒土", "发现伤口及时涂抹多菌灵", "保持环境通风"]
    },
    "audio_url": "/static/audio/mock_critical.mp3"
}
