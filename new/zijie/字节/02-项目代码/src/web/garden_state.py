import os
import json
import logging
from copy import deepcopy
from config import Config

logger = logging.getLogger(__name__)

class GardenState:
    """基于JSON文件的庭院前端UI状态持久化管理器（解决前端localStorage隔离问题）"""
    
    # 将文件存储在与 chat_memories 平级的 data 目录下
    STATE_FILE = os.path.join(Config.BASE_DIR, 'data', 'garden_state.json')

    @classmethod
    def _ensure_dir(cls):
        os.makedirs(os.path.dirname(cls.STATE_FILE), exist_ok=True)

    @classmethod
    def load_state(cls) -> dict:
        cls._ensure_dir()
        if os.path.exists(cls.STATE_FILE):
            try:
                with open(cls.STATE_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"[GardenState] 加载失败: {e}")
        return {"version": 2, "currentPetId": None, "pets": []}

    @classmethod
    def save_state(cls, state_data: dict) -> bool:
        cls._ensure_dir()
        try:
            with open(cls.STATE_FILE, 'w', encoding='utf-8') as f:
                json.dump(state_data, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logger.error(f"[GardenState] 保存失败: {e}")
            return False
