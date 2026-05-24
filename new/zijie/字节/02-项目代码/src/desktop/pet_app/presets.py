"""
Pet/status presets for the desktop pet renderer.
Resolves a (petId, status) pair to an absolute local image path.

The status keys here are the canonical 5-state set used across the project:
  happy / thirsty / sick / sleep / dying
(Old names like healthy/sleepy/sad are normalized upstream — see state_store.)
"""
import os
import sys
import json
from urllib.parse import urlparse


def _web_static_dir() -> str:
    """Locate src/web/static under both dev and PyInstaller-frozen layouts."""
    if getattr(sys, 'frozen', False):
        # PyInstaller bundles src/web/static as web/static inside _MEIPASS
        base_dir = getattr(sys, '_MEIPASS', os.path.dirname(sys.executable))
        return os.path.join(base_dir, 'web', 'static')

    # Dev layout: this file is src/desktop/pet_app/presets.py → ../../web/static
    desktop_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.normpath(os.path.join(desktop_root, '..', 'web', 'static'))


_WEB_STATIC = _web_static_dir()


def _img(rel_path: str) -> str:
    """Resolve a /static/... URL path to an absolute local file path."""
    if rel_path.startswith('/static/'):
        rel_path = rel_path[len('/static/'):]
    return os.path.join(_WEB_STATIC, rel_path.replace('/', os.sep))


def _local_static_path(url_or_path: str | None) -> str | None:
    """Resolve a Flask static URL or existing absolute path to a local file."""
    if not url_or_path:
        return None

    parsed = urlparse(url_or_path)
    path = parsed.path if parsed.scheme in ('http', 'https') else url_or_path
    if path.startswith('/static/'):
        local = _img(path)
        return local if os.path.exists(local) else None
    if os.path.isabs(path) and os.path.exists(path):
        return path
    return None


def _manifest_state_image(manifest_url: str | None, status: str | None) -> str | None:
    """Read a generated-pet manifest and resolve the requested status image."""
    manifest_path = _local_static_path(manifest_url)
    if not manifest_path:
        return None

    try:
        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)
    except (OSError, json.JSONDecodeError):
        return None

    states = manifest.get('states') if isinstance(manifest, dict) else None
    if not isinstance(states, dict) or not status:
        return None

    return _local_static_path(states.get(status))


PET_PRESETS = {
    'greenie': {'name': '绿萝宝宝', 'image': _img('/static/images/pets/pet_pothos_happy.gif')},
    'succy':   {'name': '多肉球球', 'image': _img('/static/images/pets/pet_succy_happy.gif')},
    'cacty':   {'name': '仙人掌仔', 'image': _img('/static/images/pets/pet_cacty.png')},
    'sunny':   {'name': '向日葵妹', 'image': _img('/static/images/pets/pet_sunny.png')},
}


# 5 canonical states. Some demo characters reuse one asset across states when
# we don't yet have a dedicated frame (e.g. greenie thirsty → pet_pothos_sad.gif).
PET_STATUS_IMAGES = {
    'greenie': {
        'happy':   _img('/static/images/pets/pet_pothos_happy.gif'),
        'thirsty': _img('/static/images/pets/pet_pothos_sad.gif'),
        'sick':    _img('/static/images/pets/pet_pothos_sick.gif'),
        'sleep':   _img('/static/images/pets/pet_pothos_sleepy.gif'),
        'dying':   _img('/static/images/pets/pet_pothos_dying.gif'),
    },
    'succy': {
        'happy':   _img('/static/images/pets/pet_succy_happy.gif'),
        'thirsty': _img('/static/images/pets/pet_succy_thirsty.gif'),
        'sick':    _img('/static/images/pets/pet_succy_sick.gif'),
        'sleep':   _img('/static/images/pets/pet_succy_sleepy.gif'),
        'dying':   _img('/static/images/pets/pet_succy_sad.gif'),
    },
}


# 交互动作触发的瞬时视觉,与 SSE 状态机正交。
# 故意与 PET_STATUS_IMAGES 平级,避免被 lastStatus 的解析链路意外命中。
PET_ACTION_IMAGES = {
    'greenie': {'drag': _img('/static/images/pets/pet_pothos_drag.gif')},
    'succy':   {'drag': _img('/static/images/pets/pet_succy_drag.gif')},
}


def resolve_pet_action_image(pet_id: str | None, action: str) -> str | None:
    """Resolve an action GIF (e.g. 'drag'). Returns None if not defined for this pet —
    callers should keep the current frame rather than fall back to another pet's asset."""
    if not pet_id:
        return None
    path = PET_ACTION_IMAGES.get(pet_id, {}).get(action)
    return path if path and os.path.exists(path) else None


def resolve_pet_image(
    pet_id: str | None = None,
    status: str | None = None,
    fallback_image: str | None = None,
    pet_data: dict | None = None,
    *,
    manifest_url: str | None = None,
    fallback_pet_id: str | None = None,
) -> str | None:
    """
    Resolve which image to show for a given pet+status.
    Three-layer fallback: manifestUrl > fallbackPetId+status > greenie+happy.

    The positional pet_id/fallback_image parameters are kept for older call
    sites, but petImage is intentionally not part of the fallback chain.
    """
    if isinstance(pet_data, dict):
        asset_pack = pet_data.get('assetPack')
        if isinstance(asset_pack, dict):
            manifest_url = manifest_url or asset_pack.get('manifestUrl')
        manifest_url = manifest_url or pet_data.get('manifestUrl')
        fallback_pet_id = fallback_pet_id or pet_data.get('fallbackPetId')

    manifest_path = _manifest_state_image(manifest_url, status)
    if manifest_path:
        return manifest_path

    effective_fallback_id = fallback_pet_id or pet_id
    if effective_fallback_id and status:
        path = PET_STATUS_IMAGES.get(effective_fallback_id, {}).get(status)
        if path and os.path.exists(path):
            return path

    path = PET_STATUS_IMAGES['greenie']['happy']
    return path if os.path.exists(path) else None
