"""
SettingsLoader - 读取 src/web/settings.json 中的桌面端配置
"""
import json
import os
import sys


def _candidate_settings_paths():
    override = os.environ.get('PLANT_PET_SETTINGS_PATH')
    if override:
        yield override

    if getattr(sys, 'frozen', False):
        base_dir = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
        yield os.path.join(base_dir, 'web', 'settings.json')
        yield os.path.join(os.path.dirname(sys.executable), 'settings.json')

    desktop_root = os.path.dirname(os.path.abspath(__file__))
    yield os.path.normpath(os.path.join(desktop_root, '..', 'web', 'settings.json'))
    yield os.path.join(desktop_root, 'settings.json')


def _find_settings() -> str | None:
    """从桌面端目录找到 web/settings.json。"""
    for candidate in _candidate_settings_paths():
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def _load() -> dict:
    path = _find_settings()
    if path:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data.get('plant_pet_desktop', {})
        except Exception:
            pass
    return {}


_SETTINGS = _load()


def get(key: str, default=None):
    """按点号路径取值，如 'window_size'"""
    env_key = 'PLANT_PET_' + key.upper().replace('.', '_')
    if env_key in os.environ:
        return os.environ[env_key]

    keys = key.split('.')
    obj = _SETTINGS
    for k in keys:
        if isinstance(obj, dict) and k in obj:
            obj = obj[k]
        else:
            return default
    return obj
