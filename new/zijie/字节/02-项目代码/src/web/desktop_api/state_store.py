"""
StateStore - petData 的本地 JSON 持久化
- 原子写（先写 .tmp 再 rename）
- threading.Lock 防并发
- 写入后通过 listener 通知订阅者（用于 SSE 推送）
- 旧状态名读时自动规范化到新 5 状态集合（happy/thirsty/sick/sleep/dying）
"""
import os
import json
import time
import threading
import logging
from typing import Callable, Optional

logger = logging.getLogger(__name__)


# 旧状态名 → 新 5 状态规范化表。
# 没出现在表里的字符串原样透传（包括已经是新名的、以及未知值）。
STATUS_ALIASES = {
    'healthy': 'happy',
    'sleepy':  'sleep',
    'sunburn': 'sick',
    'hungry':  'sick',
    'pest':    'sick',
    'sad':     'dying',
}


def normalize_status(status: Optional[str]) -> Optional[str]:
    """Map legacy status names to the canonical 5-state set."""
    if not status:
        return status
    return STATUS_ALIASES.get(status, status)


def _normalize_pet_data(data: Optional[dict]) -> Optional[dict]:
    """Apply status normalization to lastStatus and history[].status in place-safe copy."""
    if not isinstance(data, dict):
        return data
    out = dict(data)
    if 'lastStatus' in out:
        out['lastStatus'] = normalize_status(out.get('lastStatus'))
    history = out.get('history')
    if isinstance(history, list):
        out['history'] = [
            {**item, 'status': normalize_status(item.get('status'))}
            if isinstance(item, dict) and 'status' in item else item
            for item in history
        ]
    return out


class StateStore:
    def __init__(self, file_path: str):
        self.path = file_path
        self._lock = threading.Lock()
        self._listeners: list[Callable[[Optional[dict]], None]] = []
        os.makedirs(os.path.dirname(file_path), exist_ok=True)

    def register_listener(self, callback: Callable[[Optional[dict]], None]):
        self._listeners.append(callback)

    def _notify(self, state: Optional[dict]):
        for cb in list(self._listeners):
            try:
                cb(state)
            except Exception as e:
                logger.warning(f"[StateStore] listener error: {e}")

    def load(self) -> Optional[dict]:
        with self._lock:
            return self._load_unlocked()

    def _load_unlocked(self) -> Optional[dict]:
        if not os.path.exists(self.path):
            return None
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                raw = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.warning(f"[StateStore] load failed: {e}")
            return None
        return _normalize_pet_data(raw)

    def save(self, data: Optional[dict]) -> Optional[dict]:
        if data is None:
            self.delete()
            return None
        data = _normalize_pet_data(dict(data))
        data['lastUpdated'] = int(time.time() * 1000)
        with self._lock:
            self._write_unlocked(data)
        self._notify(data)
        return data

    def patch(self, **fields) -> dict:
        fields = _normalize_pet_data(fields) or {}
        with self._lock:
            current = self._load_unlocked() or {}
            current.update(fields)
            current['lastUpdated'] = int(time.time() * 1000)
            self._write_unlocked(current)
        self._notify(current)
        return current

    def _write_unlocked(self, data: dict):
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, self.path)

    def delete(self):
        with self._lock:
            if os.path.exists(self.path):
                os.remove(self.path)
        self._notify(None)
