"""
ChatMemory - 精灵对话历史持久化管理
职责：基于JSON文件存储每个精灵的访问记录、诊断历史和对话记忆
Agent C 实现版本：轻量级持久化，无需数据库
"""

import os
import json
import logging
import re
from copy import deepcopy
from datetime import datetime
from config import Config

logger = logging.getLogger(__name__)


class ChatMemory:
    """基于JSON文件的精灵对话历史管理器"""

    MEMORY_DIR = os.path.join(Config.BASE_DIR, 'data', 'chat_memories')
    MAX_CONVERSATIONS = getattr(Config, 'CHAT_MEMORY_MAX_CONVERSATIONS', 50)
    MAX_CARE_HISTORY = 100
    CONFIRMED_SPECIES_THRESHOLD = 0.8

    CARE_ACTION_PROFILE_FIELDS = {
        'water': 'lastWateredAt',
        'fertilize': 'lastFertilizedAt',
        'prune': 'lastPrunedAt',
        'repot': 'lastRepottedAt',
        'mist': 'lastMistedAt',
    }

    CARE_ACTION_ALIASES = {
        'watering': 'water',
        'watered': 'water',
        'water': 'water',
        '\u6d47\u6c34': 'water',
        '\u8865\u6c34': 'water',
        'fertilizer': 'fertilize',
        'fertilizing': 'fertilize',
        'fertilized': 'fertilize',
        'fertilize': 'fertilize',
        '\u65bd\u80a5': 'fertilize',
        '\u8ffd\u80a5': 'fertilize',
        'pruning': 'prune',
        'pruned': 'prune',
        'prune': 'prune',
        '\u4fee\u526a': 'prune',
        'repotting': 'repot',
        'repotted': 'repot',
        'repot': 'repot',
        '\u6362\u76c6': 'repot',
        'mist': 'mist',
        'misting': 'mist',
        '\u55b7\u96fe': 'mist',
    }

    CARE_ACTION_LABELS = {
        'water': '浇水',
        'fertilize': '施肥',
        'prune': '修剪',
        'repot': '换盆',
        'mist': '喷雾',
    }

    UNCERTAIN_NAME_MARKERS = (
        '\u63a8\u6d4b',
        '\u7591\u4f3c',
        '\u53ef\u80fd',
        '\u65e0\u6cd5',
        '\u672a\u77e5',
        'unknown',
    )
    UNKNOWN_PLANT_NAMES = {
        '',
        'unknown',
        '\u672a\u77e5\u690d\u7269',
        '\u65e0\u6cd5\u786e\u5b9a',
        '\u65e0\u6cd5\u8bc6\u522b',
    }

    @classmethod
    def _ensure_dir(cls):
        os.makedirs(cls.MEMORY_DIR, exist_ok=True)

    @classmethod
    def _get_file_path(cls, pet_id: str) -> str:
        cls._ensure_dir()
        return os.path.join(cls.MEMORY_DIR, f"{pet_id}.json")

    @classmethod
    def load(cls, pet_id: str) -> dict:
        path = cls._get_file_path(pet_id)
        if os.path.exists(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return cls._migrate(json.load(f), pet_id)
            except Exception as e:
                logger.error(f"[ChatMemory] 加载失败 {pet_id}: {e}")
        return cls._create_default(pet_id)

    @classmethod
    def _create_default(cls, pet_id: str) -> dict:
        return {
            "pet_id": pet_id,
            "plant_name": "",
            "pet_name": "",
            "personality": "",
            "created_at": datetime.now().isoformat(),
            "last_visit_at": None,
            "visit_count": 0,
            "plant_profile": None,
            "care_history": [],
            "conversations": []
        }

    @classmethod
    def _migrate(cls, data: dict, pet_id: str) -> dict:
        if not isinstance(data, dict):
            return cls._create_default(pet_id)

        data.setdefault('pet_id', pet_id)
        data.setdefault('plant_name', '')
        data.setdefault('pet_name', '')
        data.setdefault('personality', '')
        data.setdefault('created_at', datetime.now().isoformat())
        data.setdefault('last_visit_at', None)
        data.setdefault('visit_count', 0)

        if not isinstance(data.get('conversations'), list):
            legacy_history = data.get('history')
            data['conversations'] = legacy_history if isinstance(legacy_history, list) else []

        if not isinstance(data.get('care_history'), list):
            data['care_history'] = []

        if 'plant_profile' not in data or data.get('plant_profile') is None:
            camel_profile = data.get('plantProfile')
            data['plant_profile'] = deepcopy(camel_profile) if isinstance(camel_profile, dict) else None

        if data.get('plant_profile') is not None and not isinstance(data.get('plant_profile'), dict):
            data['plant_profile'] = None

        return data

    @classmethod
    def save(cls, data: dict):
        path = cls._get_file_path(data.get('pet_id', ''))
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[ChatMemory] 保存失败: {e}")

    @classmethod
    def _now_iso(cls) -> str:
        return datetime.now().isoformat()

    @classmethod
    def _coerce_confidence(cls, value):
        if value is None:
            return None
        try:
            confidence = float(value)
        except (TypeError, ValueError):
            match = re.search(r'\d+(?:\.\d+)?', str(value))
            if not match:
                return None
            confidence = float(match.group(0))
            if '%' in str(value) or confidence > 1:
                confidence = confidence / 100
        return max(0.0, min(1.0, confidence))

    @classmethod
    def _is_blank(cls, value) -> bool:
        return value is None or value == '' or value == [] or value == {}

    @classmethod
    def _has_uncertain_name_marker(cls, name: str) -> bool:
        text = str(name or '').lower()
        return any(marker in text for marker in cls.UNCERTAIN_NAME_MARKERS)

    @classmethod
    def _canonical_plant_name(cls, name: str) -> str:
        text = str(name or '').strip().lower()
        for marker in cls.UNCERTAIN_NAME_MARKERS:
            text = text.replace(marker, '')
        return re.sub(r'[\s\(\)\[\]{}<>_\-\u3000\uff08\uff09\u3010\u3011]+', '', text)

    @classmethod
    def _is_meaningful_plant_name(cls, name: str) -> bool:
        raw = str(name or '').strip().lower()
        if raw in cls.UNKNOWN_PLANT_NAMES:
            return False
        if any(token in raw for token in ('\u65e0\u6cd5\u786e\u5b9a', '\u65e0\u6cd5\u8bc6\u522b', '\u672a\u77e5\u690d\u7269')):
            return False
        canonical = cls._canonical_plant_name(name)
        if canonical in cls.UNKNOWN_PLANT_NAMES:
            return False
        return bool(canonical)

    @classmethod
    def _is_confirmed_plant_name(cls, name: str) -> bool:
        return cls._is_meaningful_plant_name(name) and not cls._has_uncertain_name_marker(name)

    @classmethod
    def _normalize_visible_traits(cls, traits):
        if traits is None:
            return []
        if isinstance(traits, str):
            return [traits]
        if isinstance(traits, list):
            return [item for item in traits if item]
        return []

    @classmethod
    def _normalize_plant_profile(cls, profile: dict, fallback: dict = None) -> dict | None:
        if not isinstance(profile, dict):
            return None
        fallback = fallback or {}

        plant_name = (
            profile.get('plantName') or profile.get('plant_name') or profile.get('name') or
            fallback.get('plantName') or fallback.get('plant_name') or fallback.get('name') or
            ''
        )
        confidence = cls._coerce_confidence(
            profile.get('confidence') if profile.get('confidence') is not None else fallback.get('confidence')
        )
        visible_traits = cls._normalize_visible_traits(
            profile.get('visibleTraits') or profile.get('observed_features') or profile.get('observedFeatures') or
            fallback.get('visibleTraits') or fallback.get('observed_features') or fallback.get('observedFeatures')
        )

        normalized = {
            'plantName': str(plant_name).strip() if plant_name else '',
            'plantProfile': (
                profile.get('plantProfile') or profile.get('plant_profile') or
                fallback.get('plantProfile') or fallback.get('plant_profile') or ''
            ),
            'confidence': confidence,
            'leafShape': profile.get('leafShape') or profile.get('leaf_shape') or fallback.get('leafShape') or fallback.get('leaf_shape') or '',
            'mainColor': profile.get('mainColor') or profile.get('main_color') or fallback.get('mainColor') or fallback.get('main_color') or '',
            'potColor': profile.get('potColor') or profile.get('pot_color') or fallback.get('potColor') or fallback.get('pot_color') or '',
            'visibleTraits': visible_traits,
            'likelyCandidates': (
                profile.get('likelyCandidates') or profile.get('likely_candidates') or
                fallback.get('likelyCandidates') or fallback.get('likely_candidates') or []
            ),
            'uncertaintyReason': (
                profile.get('uncertaintyReason') or profile.get('uncertainty_reason') or
                fallback.get('uncertaintyReason') or fallback.get('uncertainty_reason') or ''
            ),
        }

        for key, value in profile.items():
            if key not in normalized and key not in {'plant_name', 'plant_profile', 'leaf_shape', 'main_color', 'pot_color'}:
                normalized[key] = deepcopy(value)

        useful_values = [value for key, value in normalized.items() if key != 'confidence' and not cls._is_blank(value)]
        if confidence is None and not useful_values:
            return None
        return normalized

    @classmethod
    def _extract_plant_profile_from_diagnosis(cls, diagnosis_data: dict) -> dict | None:
        if not isinstance(diagnosis_data, dict):
            return None

        source = diagnosis_data.get('plantProfile')
        if not isinstance(source, dict):
            source = {}

        fallback = {
            'plantName': diagnosis_data.get('plant_name') or diagnosis_data.get('plantName') or diagnosis_data.get('name'),
            'plantProfile': diagnosis_data.get('plant_profile'),
            'confidence': diagnosis_data.get('confidence'),
            'visibleTraits': diagnosis_data.get('observed_features') or diagnosis_data.get('symptoms'),
            'likelyCandidates': diagnosis_data.get('likely_candidates'),
            'uncertaintyReason': diagnosis_data.get('uncertainty_reason'),
        }
        return cls._normalize_plant_profile(source, fallback)

    @classmethod
    def _is_confirmed_species_change(cls, existing: dict, incoming: dict) -> bool:
        old_name = existing.get('plantName') or existing.get('plant_name') or ''
        new_name = incoming.get('plantName') or incoming.get('plant_name') or ''
        if not cls._is_meaningful_plant_name(new_name):
            return False

        old_canonical = cls._canonical_plant_name(old_name)
        new_canonical = cls._canonical_plant_name(new_name)
        new_confidence = cls._coerce_confidence(incoming.get('confidence')) or 0.0

        if not cls._is_meaningful_plant_name(old_name):
            return True

        if old_canonical == new_canonical:
            return cls._has_uncertain_name_marker(old_name) and cls._is_confirmed_plant_name(new_name)

        return cls._is_confirmed_plant_name(new_name) and new_confidence >= cls.CONFIRMED_SPECIES_THRESHOLD

    @classmethod
    def _should_update_plant_profile(cls, existing: dict, incoming: dict) -> bool:
        if not isinstance(existing, dict) or not existing:
            return True
        incoming_confidence = cls._coerce_confidence(incoming.get('confidence')) or 0.0
        existing_confidence = cls._coerce_confidence(existing.get('confidence')) or 0.0
        if incoming_confidence > existing_confidence:
            return True
        return cls._is_confirmed_species_change(existing, incoming)

    @classmethod
    def _merge_profile_values(cls, existing: dict, incoming: dict) -> dict:
        merged = deepcopy(existing) if isinstance(existing, dict) else {}
        for key, value in incoming.items():
            if key == 'plantName':
                if cls._is_meaningful_plant_name(value):
                    merged[key] = value
            elif key == 'confidence':
                if value is not None:
                    merged[key] = value
            elif not cls._is_blank(value):
                merged[key] = deepcopy(value)
        return merged

    @classmethod
    def _apply_plant_profile(cls, data: dict, incoming_profile: dict | None) -> bool:
        incoming = cls._normalize_plant_profile(incoming_profile or {})
        if not incoming:
            return False

        now = cls._now_iso()
        existing = data.get('plant_profile')
        if not isinstance(existing, dict) or not existing:
            profile = cls._merge_profile_values({}, incoming)
            if 'plantName' not in profile and incoming.get('plantName'):
                profile['plantName'] = incoming['plantName']
            profile.setdefault('firstSeenAt', now)
            profile['lastUpdatedAt'] = now
            if cls._is_confirmed_plant_name(profile.get('plantName', '')):
                profile['lastConfirmedAt'] = now
            data['plant_profile'] = profile
            if profile.get('plantName'):
                data['plant_name'] = profile['plantName']
            return True

        if not cls._should_update_plant_profile(existing, incoming):
            return False

        was_species_change = cls._is_confirmed_species_change(existing, incoming)
        profile = cls._merge_profile_values(existing, incoming)
        profile.setdefault('firstSeenAt', existing.get('firstSeenAt') or now)
        profile['lastUpdatedAt'] = now
        if was_species_change or cls._is_confirmed_plant_name(profile.get('plantName', '')):
            profile['lastConfirmedAt'] = now
        data['plant_profile'] = profile
        if profile.get('plantName'):
            data['plant_name'] = profile['plantName']
        return True

    @classmethod
    def _update_pet_metadata(cls, data: dict, pet_info: dict = None) -> bool:
        if not pet_info:
            return False
        changed = False
        field_map = {
            'plant_name': ('plant_name', 'plantName'),
            'pet_name': ('pet_name', 'petName'),
            'personality': ('personality',),
        }
        for target, aliases in field_map.items():
            value = None
            for alias in aliases:
                value = pet_info.get(alias)
                if value:
                    break
            if value and data.get(target) != value:
                data[target] = value
                changed = True

        profile = pet_info.get('plantProfile') or pet_info.get('plant_profile')
        if isinstance(profile, dict):
            changed = cls._apply_plant_profile(data, profile) or changed
        return changed

    @classmethod
    def record_plant_profile(cls, pet_id: str, plant_profile: dict, pet_info: dict = None) -> dict | None:
        data = cls.load(pet_id)
        changed = cls._update_pet_metadata(data, pet_info)
        changed = cls._apply_plant_profile(data, plant_profile) or changed
        if changed:
            cls.save(data)
        return deepcopy(data.get('plant_profile')) if isinstance(data.get('plant_profile'), dict) else None

    @classmethod
    def get_plant_profile(cls, pet_id: str) -> dict | None:
        data = cls.load(pet_id)
        profile = data.get('plant_profile')
        return deepcopy(profile) if isinstance(profile, dict) else None

    @classmethod
    def record_visit(cls, pet_id: str, pet_info: dict = None) -> dict:
        """
        记录访问，返回上次访问时间和完整记忆数据

        Args:
            pet_id: 精灵ID
            pet_info: 可选，包含 plant_name, pet_name, personality

        Returns:
            {"last_visit_at", "visit_count", "conversations", "time_since", "history_summary"}
        """
        data = cls.load(pet_id)
        now = datetime.now().isoformat()
        last_visit = data.get('last_visit_at')

        # 更新访问信息
        data['last_visit_at'] = now
        data['visit_count'] = data.get('visit_count', 0) + 1

        cls._update_pet_metadata(data, pet_info)

        cls.save(data)

        return {
            "last_visit_at": last_visit,
            "visit_count": data['visit_count'],
            "plant_profile": deepcopy(data.get('plant_profile')),
            "conversations": data.get('conversations', []),
            "time_since": cls.get_time_since_text(last_visit),
            "history_summary": cls._summarize_history(data)
        }

    @classmethod
    def record_diagnosis(cls, pet_id: str, diagnosis_data: dict, persona_data: dict,
                         pet_info: dict = None):
        """
        记录诊断对话（用户拍照检查精灵状态）
        """
        data = cls.load(pet_id)

        cls._update_pet_metadata(data, pet_info)
        cls._apply_plant_profile(data, cls._extract_plant_profile_from_diagnosis(diagnosis_data))

        entry = {
            "timestamp": datetime.now().isoformat(),
            "type": "diagnosis",
            "diagnosis": diagnosis_data,
            "persona": persona_data
        }

        data.setdefault('conversations', []).append(entry)
        if len(data['conversations']) > cls.MAX_CONVERSATIONS:
            data['conversations'] = data['conversations'][-cls.MAX_CONVERSATIONS:]

        cls.save(data)
        logger.info(f"[ChatMemory] 记录诊断: pet={pet_id}, conversations={len(data['conversations'])}")
        return {
            "recorded_at": entry["timestamp"],
            "plant_profile": deepcopy(data.get('plant_profile')),
            "history_summary": cls._summarize_history(data),
        }

    @classmethod
    def record_chat(cls, pet_id: str, user_message: str, ai_response: str):
        """
        记录用户与精灵的自由聊天
        """
        data = cls.load(pet_id)

        entry = {
            "timestamp": datetime.now().isoformat(),
            "type": "chat",
            "user_message": user_message,
            "ai_response": ai_response
        }

        data.setdefault('conversations', []).append(entry)
        if len(data['conversations']) > cls.MAX_CONVERSATIONS:
            data['conversations'] = data['conversations'][-cls.MAX_CONVERSATIONS:]

        cls.save(data)

    @classmethod
    def _normalize_care_action(cls, action: str) -> str:
        key = str(action or '').strip().lower()
        return cls.CARE_ACTION_ALIASES.get(key, key or 'care')

    @classmethod
    def _ensure_profile_for_care(cls, data: dict, pet_info: dict = None) -> dict:
        profile = data.get('plant_profile')
        if isinstance(profile, dict):
            return profile

        plant_name = ''
        if pet_info:
            plant_name = pet_info.get('plant_name') or pet_info.get('plantName') or ''
        plant_name = plant_name or data.get('plant_name') or ''
        now = cls._now_iso()
        profile = {
            'plantName': plant_name,
            'confidence': 0.0,
            'visibleTraits': [],
            'firstSeenAt': now,
            'lastUpdatedAt': now,
        }
        data['plant_profile'] = profile
        return profile

    @classmethod
    def record_care_action(cls, pet_id: str, action: str, note: str = '',
                           pet_info: dict = None, occurred_at: str = None) -> dict:
        """
        Record a user care check-in for one pet and mirror scheduler-critical
        timestamps onto plant_profile.
        """
        data = cls.load(pet_id)
        cls._update_pet_metadata(data, pet_info)

        now = occurred_at or cls._now_iso()
        normalized_action = cls._normalize_care_action(action)
        entry = {
            "timestamp": now,
            "type": "care",
            "action": normalized_action,
            "action_label": cls.CARE_ACTION_LABELS.get(normalized_action, normalized_action),
            "raw_action": action,
            "note": note or "",
        }

        data.setdefault('care_history', []).append(entry)
        if len(data['care_history']) > cls.MAX_CARE_HISTORY:
            data['care_history'] = data['care_history'][-cls.MAX_CARE_HISTORY:]
        data.setdefault('conversations', []).append(deepcopy(entry))
        if len(data['conversations']) > cls.MAX_CONVERSATIONS:
            data['conversations'] = data['conversations'][-cls.MAX_CONVERSATIONS:]

        profile = cls._ensure_profile_for_care(data, pet_info)
        profile['lastCareActionAt'] = now
        field = cls.CARE_ACTION_PROFILE_FIELDS.get(normalized_action)
        if field:
            profile[field] = now
        profile['lastUpdatedAt'] = now

        cls.save(data)
        logger.info(f"[ChatMemory] 记录护理: pet={pet_id}, action={normalized_action}")
        return {
            "record": deepcopy(entry),
            "plant_profile": deepcopy(profile),
            "care_history": deepcopy(data.get('care_history', [])),
        }

    @classmethod
    def get_history(cls, pet_id: str, limit: int = 50) -> dict:
        """
        获取精灵的完整历史记录
        """
        data = cls.load(pet_id)
        conversations = data.get('conversations', [])
        return {
            "pet_id": pet_id,
            "pet_name": data.get('pet_name', ''),
            "plant_name": data.get('plant_name', ''),
            "plant_profile": deepcopy(data.get('plant_profile')),
            "plantProfile": deepcopy(data.get('plant_profile')),
            "visit_count": data.get('visit_count', 0),
            "last_visit_at": data.get('last_visit_at'),
            "time_since": cls.get_time_since_text(data.get('last_visit_at')),
            "care_history": deepcopy(data.get('care_history', [])),
            "conversations": conversations[-limit:] if limit else conversations
        }

    @classmethod
    def get_time_since_text(cls, last_visit_iso: str) -> str:
        """
        计算人性化的'多久前'
        返回如："刚刚", "5分钟前", "3小时前", "2天前", "1周前", "3个月前"
        """
        if not last_visit_iso:
            return None

        try:
            last = datetime.fromisoformat(last_visit_iso.replace('Z', '+00:00'))
            now = datetime.now(last.tzinfo) if last.tzinfo else datetime.now()
            delta = now - last

            total_seconds = delta.total_seconds()
            minutes = int(total_seconds / 60)
            hours = int(minutes / 60)
            days = int(hours / 24)

            if minutes < 1:
                return "刚刚"
            elif minutes < 60:
                return f"{minutes}分钟前"
            elif hours < 24:
                return f"{hours}小时前"
            elif days == 1:
                return "昨天"
            elif days < 7:
                return f"{days}天前"
            elif days < 14:
                return "1周前"
            elif days < 30:
                weeks = int(days / 7)
                return f"{weeks}周前"
            elif days < 60:
                return "1个月前"
            elif days < 365:
                months = int(days / 30)
                return f"{months}个月前"
            else:
                years = int(days / 365)
                return f"{years}年前"
        except Exception as e:
            logger.warning(f"[ChatMemory] 时间计算失败: {e}")
            return None

    @classmethod
    def get_recent_history_for_prompt(cls, pet_id: str, max_entries: int = 5) -> str:
        """
        获取格式化的近期历史，用于注入LLM prompt
        """
        data = cls.load(pet_id)
        conversations = data.get('conversations', [])

        if not conversations:
            return ""

        recent = conversations[-max_entries:]
        lines = ["【你和主人的历史互动记录】"]

        for entry in recent:
            ts = entry.get('timestamp', '')
            try:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                time_str = dt.strftime("%m月%d日")
            except:
                time_str = ts[:10] if ts else "未知日期"

            if entry.get('type') == 'diagnosis':
                persona = entry.get('persona', {})
                diagnosis = entry.get('diagnosis', {})
                mood = persona.get('mood', '未知')
                monologue = persona.get('monologue', '')
                severity = diagnosis.get('severity', diagnosis.get('status', '未知'))
                lines.append(
                    f"- {time_str}: 主人来看望你，你的状态是「{severity}」({mood})，"
                    f"你说：「{monologue[:60]}{'...' if len(monologue) > 60 else ''}」"
                )
            elif entry.get('type') == 'chat':
                user_msg = entry.get('user_message', '')
                ai_resp = entry.get('ai_response', '')
                lines.append(
                    f"- {time_str}: 主人对你说：「{user_msg[:40]}{'...' if len(user_msg) > 40 else ''}」"
                    f"，你回复：「{ai_resp[:60]}{'...' if len(ai_resp) > 60 else ''}」"
                )
            elif entry.get('type') == 'care':
                action_label = entry.get('action_label') or entry.get('action') or '养护'
                note = entry.get('note') or ''
                note_text = f"，备注：{note[:40]}{'...' if len(note) > 40 else ''}" if note else ''
                lines.append(f"- {time_str}: 主人完成了一次「{action_label}」打卡{note_text}")

        return "\n".join(lines)

    @classmethod
    def get_care_summary_for_prompt(cls, pet_id: str) -> str:
        """
        获取养护摘要，用于注入LLM prompt
        """
        data = cls.load(pet_id)
        care_history = data.get('care_history', [])
        if not care_history:
            return ""

        lines = []
        recent_care = care_history[-5:]
        for entry in recent_care:
            ts = entry.get('timestamp', '')
            try:
                dt = datetime.fromisoformat(ts.replace('Z', '+00:00'))
                time_str = dt.strftime("%m月%d日")
            except:
                time_str = ts[:10] if ts else "未知日期"
            action_label = entry.get('action_label') or entry.get('action') or '养护'
            lines.append(f"- {time_str} 主人给你{action_label}了")

        # 统计
        water_count = sum(1 for c in care_history if c.get('action') == 'water')
        fertilize_count = sum(1 for c in care_history if c.get('action') == 'fertilize')
        summary = "\n".join(lines)
        if water_count or fertilize_count:
            summary += f"\n（累计：浇水{water_count}次，施肥{fertilize_count}次）"
        return summary

    @classmethod
    def get_emotional_bond_for_prompt(cls, pet_id: str) -> str:
        """
        生成情感羁绊描述，用于注入LLM prompt
        """
        data = cls.load(pet_id)
        visit_count = data.get('visit_count', 0)
        conversations = data.get('conversations', [])
        care_history = data.get('care_history', [])

        if visit_count <= 1:
            return "你们刚刚相识，一切都像新芽破土般新鲜。"

        chat_count = sum(1 for c in conversations if c.get('type') == 'chat')
        care_count = len(care_history) if isinstance(care_history, list) else 0

        lines = []
        if visit_count >= 30:
            lines.append("你们已经相伴很久，根系和心都深深交织在一起。")
        elif visit_count >= 15:
            lines.append("你们已是老朋友，每次见面都像阳光照进窗台。")
        elif visit_count >= 5:
            lines.append("你们渐渐熟悉，像土壤和根系慢慢融为一体。")
        else:
            lines.append("你们正在慢慢了解彼此，像幼苗适应新环境。")

        if chat_count >= 10:
            lines.append(f"你们聊过{chat_count}次天，你记得主人的很多心事。")
        elif chat_count >= 3:
            lines.append(f"你们聊过{chat_count}次天，每次对话你都很珍惜。")

        if care_count >= 5:
            lines.append(f"主人细心地照顾你{care_count}次了，你感激这份呵护。")
        elif care_count >= 1:
            lines.append(f"主人{care_count}次为你浇水施肥，你记得每一次滋养。")

        return "\n".join(lines)

    @classmethod
    def get_memory_context(cls, pet_id: str) -> dict:
        """
        获取完整的记忆上下文，供ChatAgent使用
        """
        data = cls.load(pet_id)
        history_summary = cls._summarize_history(data)
        return {
            "time_since": cls.get_time_since_text(data.get('last_visit_at')),
            "history_summary": history_summary,
            "recent_history_prompt": cls.get_recent_history_for_prompt(pet_id),
            "care_summary": cls.get_care_summary_for_prompt(pet_id),
            "emotional_bond": cls.get_emotional_bond_for_prompt(pet_id),
        }

    @classmethod
    def get_chat_history(cls, pet_id: str, max_rounds: int = 10) -> list:
        """
        获取格式化的对话历史，用于注入ChatAgent的messages
        Returns: [{"role": "user"/"assistant", "content": str}, ...]
        """
        data = cls.load(pet_id)
        conversations = data.get('conversations', [])

        history = []
        chat_entries = [c for c in conversations if c.get('type') == 'chat']

        for entry in chat_entries[-max_rounds:]:
            user_msg = entry.get('user_message', '').strip()
            ai_resp = entry.get('ai_response', '').strip()
            if user_msg:
                history.append({"role": "user", "content": user_msg})
            if ai_resp:
                history.append({"role": "assistant", "content": ai_resp})

        return history

    @classmethod
    def get_pet_info(cls, pet_id: str) -> dict:
        """获取宠物的基础信息"""
        data = cls.load(pet_id)
        return {
            "pet_id": pet_id,
            "pet_name": data.get('pet_name', ''),
            "plant_name": data.get('plant_name', ''),
            "personality": data.get('personality', ''),
            "plant_profile": deepcopy(data.get('plant_profile')),
            "plantProfile": deepcopy(data.get('plant_profile')),
            "visit_count": data.get('visit_count', 0),
            "last_visit_at": data.get('last_visit_at'),
        }

    @classmethod
    def delete_pet(cls, pet_id: str) -> bool:
        """
        删除指定精灵的记忆文件
        """
        path = cls._get_file_path(pet_id)
        if os.path.exists(path):
            try:
                os.remove(path)
                logger.info(f"[ChatMemory] 已删除宠物记忆: {pet_id}")
                return True
            except Exception as e:
                logger.error(f"[ChatMemory] 删除失败 {pet_id}: {e}")
        return False

    @classmethod
    def _summarize_history(cls, data: dict) -> dict:
        """汇总历史统计信息"""
        conversations = data.get('conversations', [])
        care_history = data.get('care_history', [])
        diagnosis_count = sum(1 for c in conversations if c.get('type') == 'diagnosis')
        chat_count = sum(1 for c in conversations if c.get('type') == 'chat')

        # 获取最近一次诊断的严重程度
        last_severity = None
        for c in reversed(conversations):
            if c.get('type') == 'diagnosis':
                diag = c.get('diagnosis', {})
                last_severity = diag.get('severity', diag.get('status'))
                break

        return {
            "total_interactions": len(conversations),
            "diagnosis_count": diagnosis_count,
            "chat_count": chat_count,
            "care_count": len(care_history) if isinstance(care_history, list) else 0,
            "last_severity": last_severity
        }
