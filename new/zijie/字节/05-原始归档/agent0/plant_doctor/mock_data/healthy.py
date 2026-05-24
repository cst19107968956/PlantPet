"""
健康状态 Mock数据
"""

MOCK_RESPONSE = {
    "preliminary": {
        "plant_name": "绿萝",
        "plant_name_en": "Epipremnum aureum",
        "plant_profile": "天南星科藤本植物，喜半阴湿润环境，耐阴性强，忌强光直射",
        "symptoms": [],
        "severity": "健康",
        "diagnosis": "植物状态良好，叶片翠绿饱满，无明显病虫害迹象",
        "causes": [],
        "confidence": 0.95,
        "seasonal_context": "当前为生长期，状态符合预期",
        "growth_stage": "生长期"
    },
    "need_questions": False,
    "questions": [],
    "session_id": "mock-healthy-session"
}

MOCK_DIAGNOSIS = {
    "success": True,
    "image_url": "/static/uploads/mock_healthy.jpg",
    "diagnosis": {
        "plant_name": "绿萝",
        "symptoms": [],
        "severity": "健康",
        "diagnosis": "植物状态良好，养护得当",
        "causes": [],
        "confidence": 0.95,
        "evidence": {
            "visual": ["叶片翠绿饱满", "无黄斑枯叶", "茎节粗壮"],
            "qa": []
        },
        "recommendations": ["继续保持当前养护方式", "可每月施一次稀薄液肥"]
    },
    "persona": {
        "mood": "开心",
        "monologue": "主人主人！我在这里住得好舒服呀～每天晒着柔柔的光，喝着刚刚好的水，叶子都绿油油的。谢谢你这么细心地照顾我，我会继续努力长大，把家里打扮得更漂亮的！",
        "catchphrase": "绿萝开心，家里常青"
    },
    "treatment": {
        "urgency_level": "本周",
        "steps": [
            {
                "action": "继续保持当前浇水频率（土表干了再浇）",
                "reason": "当前湿度适宜",
                "frequency": "每周1-2次",
                "alternative": "如果不确定，用手指插入土中2cm感受湿度",
                "feasibility": "立即能做"
            },
            {
                "action": "每月施一次稀释的观叶植物营养液",
                "reason": "生长期需要适量养分",
                "frequency": "每月1次",
                "alternative": "如果没有营养液，可用稀释的淘米水代替",
                "feasibility": "需要准备"
            }
        ],
        "recovery_time": "已处于最佳状态",
        "prevention": ["避免阳光直射", "冬季注意保暖，温度不低于10°C", "定期擦拭叶片灰尘"]
    },
    "audio_url": "/static/audio/mock_healthy.mp3"
}
