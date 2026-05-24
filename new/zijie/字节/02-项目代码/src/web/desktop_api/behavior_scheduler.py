"""
BehaviorScheduler - 状态漂移定时器
根据配置阈值，每 interval 检查一次浇水和用户互动时间，自动漂移 lastStatus。
修改后 store.save 会经 listener 自动 SSE 广播，桌宠端即时感知。
"""
import threading
import time
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)

TERMINAL_DIAGNOSIS_STATUSES = {'sick', 'dying'}
SCHEDULER_ELIGIBLE_STATUSES = {'happy', 'sleep', 'thirsty'}
DRIFT_STATUS_THOUGHTS = {
    'thirsty': '土壤干干的，好渴呀...',
    'sleep': '好久没人陪我了，有点犯困...',
}
DEFAULT_DRIFT_RULES = {
    'thirsty_after_hours': 48,
    'sleep_after_hours': 8,
}


def _positive_float(value: Any, fallback: float) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return fallback
    return parsed if parsed > 0 else fallback


def _normalize_rules(rules: Optional[Dict[str, Any]]) -> Dict[str, float]:
    """Normalize Config.DESKTOP_DRIFT_RULES into explicit hour thresholds."""
    if not isinstance(rules, dict):
        rules = {}
    return {
        'thirsty_after_hours': _positive_float(
            rules.get('thirsty_after_hours'),
            DEFAULT_DRIFT_RULES['thirsty_after_hours'],
        ),
        'sleep_after_hours': _positive_float(
            rules.get('sleep_after_hours'),
            DEFAULT_DRIFT_RULES['sleep_after_hours'],
        ),
    }


def _to_epoch_ms(value: Any) -> Optional[int]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if not isinstance(value, str) or not value.strip():
        return None

    text = value.strip()
    try:
        dt = datetime.fromisoformat(text.replace('Z', '+00:00') if text.endswith('Z') else text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


class BehaviorScheduler:
    def __init__(
        self,
        store,
        interval_seconds: int = 1800,
        drift_rules: Dict[str, Any] = None,
        history_limit: int = 30,
        auto_advice: str = '该来看看我啦~',
    ):
        self.store = store
        self.interval = interval_seconds
        self.drift_rules = _normalize_rules(drift_rules or {})
        self.history_limit = history_limit
        self.auto_advice = auto_advice
        self._stop_evt = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name='BehaviorScheduler')
        self._thread.start()
        logger.info(f"[BehaviorScheduler] started, interval={self.interval}s, rules={self.drift_rules}")

    def stop(self):
        self._stop_evt.set()

    def _loop(self):
        while not self._stop_evt.wait(self.interval):
            try:
                self.tick()
            except Exception as e:
                logger.error(f"[BehaviorScheduler] tick failed: {e}", exc_info=True)

    def tick(self):
        """Public for manual triggering / tests."""
        state = self.store.load()
        if not state or not state.get('lastStatus'):
            return

        last_status = state['lastStatus']
        result = self._next_drift(state, last_status)
        if not result:
            return

        new_status, thought, hours = result
        now_iso = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        history = state.get('history') or []
        history.append({
            'time': now_iso,
            'status': new_status,
            'thought': thought,
            'advice': self.auto_advice,
            'image': None,
            'auto': True,
        })
        state['lastStatus'] = new_status
        state['lastThought'] = thought
        state['history'] = history[-self.history_limit:]
        self.store.save(state)
        logger.info(f"[BehaviorScheduler] drift {last_status} -> {new_status} (after {hours:.1f}h)")

    def _next_drift(self, state: dict, current_status: str):
        """Return (new_status, thought, hours) for scheduler-owned states only."""
        if current_status in TERMINAL_DIAGNOSIS_STATUSES:
            return None
        if current_status not in SCHEDULER_ELIGIBLE_STATUSES:
            return None

        now_ms = int(time.time() * 1000)

        plant_profile = state.get('plantProfile') if isinstance(state.get('plantProfile'), dict) else {}
        watered_ms = _to_epoch_ms(plant_profile.get('lastWateredAt') or state.get('lastWateredAt'))
        if watered_ms is not None:
            thirsty_hours = (now_ms - watered_ms) / (1000 * 3600)
            if current_status != 'thirsty' and thirsty_hours >= self.drift_rules['thirsty_after_hours']:
                return 'thirsty', DRIFT_STATUS_THOUGHTS['thirsty'], thirsty_hours

        user_ms = self._last_user_interaction_ms(state)
        if user_ms is None or current_status != 'happy':
            return None

        sleep_hours = (now_ms - user_ms) / (1000 * 3600)
        if sleep_hours >= self.drift_rules['sleep_after_hours']:
            return 'sleep', DRIFT_STATUS_THOUGHTS['sleep'], sleep_hours

        return None

    def _last_user_interaction_ms(self, state: dict) -> Optional[int]:
        """Find the latest user-driven timestamp, ignoring scheduler-created history entries."""
        candidates = [
            _to_epoch_ms(state.get('lastInteractedAt')),
            _to_epoch_ms(state.get('lastPhotoAt')),
            _to_epoch_ms(state.get('createdAt')),
        ]
        plant_profile = state.get('plantProfile') if isinstance(state.get('plantProfile'), dict) else {}
        candidates.extend([
            _to_epoch_ms(plant_profile.get('lastCareActionAt')),
            _to_epoch_ms(plant_profile.get('lastWateredAt')),
            _to_epoch_ms(plant_profile.get('lastFertilizedAt')),
        ])
        history = state.get('history') or []
        for record in reversed(history):
            if not isinstance(record, dict):
                continue
            if record.get('auto'):
                continue
            candidates.append(_to_epoch_ms(record.get('time')))
        candidates.append(_to_epoch_ms(state.get('lastUpdated')))
        valid = [ts for ts in candidates if ts is not None]
        return max(valid) if valid else None
