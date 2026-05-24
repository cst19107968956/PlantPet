r"""
desktop_api - 为桌宠端接入预留的稳定接口
本目录所有代码独立于主业务，可以整体 merge / revert。

提供的端点（约定不变）：
  GET    /api/state          返回 {petData: <obj|null>}
  POST   /api/state          整体替换 petData
  PATCH  /api/state          部分字段更新
  DELETE /api/state          重置宠物
  GET    /api/state/events   SSE 推送 petData 变化

数据落盘：%APPDATA%\PlantPet\state.json （Windows）
        ~/.config/PlantPet/state.json （Linux/Mac）
可用环境变量 PLANT_PET_STATE_PATH 覆盖。
"""
import os
import logging
from flask import Blueprint, request, jsonify, Response, stream_with_context

from config import Config
from chat_memory import ChatMemory
from pet_factory import DEMO_ASSET_FAMILIES, match_demo_asset_family
from .state_store import StateStore
from .sse_broker import SSEBroker
from .behavior_scheduler import BehaviorScheduler

logger = logging.getLogger(__name__)


def _default_state_path() -> str:
    base = os.environ.get('APPDATA') or os.path.expanduser('~/.config')
    return os.path.join(base, Config.DESKTOP_STATE_FILE_NAME)


STATE_PATH = os.environ.get('PLANT_PET_STATE_PATH', _default_state_path())

state_store = StateStore(STATE_PATH)
sse_broker = SSEBroker(
    keepalive_interval=Config.SSE_KEEPALIVE_INTERVAL,
    queue_maxsize=Config.SSE_QUEUE_MAXSIZE,
)
scheduler = BehaviorScheduler(
    state_store,
    interval_seconds=Config.DESKTOP_DRIFT_INTERVAL,
    drift_rules=Config.DESKTOP_DRIFT_RULES,
    history_limit=Config.DESKTOP_HISTORY_LIMIT,
    auto_advice=Config.DESKTOP_AUTO_ADVICE,
)

state_store.register_listener(sse_broker.publish)

bp = Blueprint('desktop_api', __name__, url_prefix='/api/state')


def _memory_pet_id(data: dict | None) -> str | None:
    if not isinstance(data, dict):
        return None
    return (
        data.get('petUuid') or
        data.get('memoryPetId') or
        data.get('pet_id') or
        data.get('petId')
    )


def _pet_info_from_state(data: dict) -> dict:
    return {
        'plant_name': data.get('plantName') or data.get('plant_name') or '',
        'pet_name': data.get('petName') or data.get('pet_name') or '',
        'personality': data.get('personality') or '',
    }


def _sync_plant_profile_from_memory(data: dict | None, existing: dict | None = None) -> dict | None:
    if not isinstance(data, dict):
        return data

    effective = dict(existing or {})
    effective.update(data)
    pet_id = _memory_pet_id(effective)
    if not pet_id:
        return data

    incoming_profile = effective.get('plantProfile') or effective.get('plant_profile')
    profile = None
    try:
        if isinstance(incoming_profile, dict):
            profile = ChatMemory.record_plant_profile(
                pet_id,
                incoming_profile,
                pet_info=_pet_info_from_state(effective),
            )
        else:
            profile = ChatMemory.get_plant_profile(pet_id)
    except Exception as e:
        logger.warning(f"[desktop_api] plantProfile sync failed: {e}")
        return data

    if not profile:
        return data

    synced = dict(data)
    synced['plantProfile'] = profile
    if profile.get('plantName'):
        synced['plantName'] = profile['plantName']
    return synced


def _normalize_asset_pack_from_profile(data: dict | None) -> dict | None:
    if not isinstance(data, dict):
        return data

    profile = data.get('plantProfile') if isinstance(data.get('plantProfile'), dict) else {}
    family = match_demo_asset_family(profile or data.get('plantName') or '')
    family_assets = DEMO_ASSET_FAMILIES.get(family)
    if not family_assets:
        return data

    synced = dict(data)
    synced['fallbackPetId'] = family
    synced['presetId'] = family
    synced['petType'] = family_assets['displayName']
    synced['petImage'] = family_assets['states']['happy']

    asset_pack = dict(synced.get('assetPack') or {})
    asset_pack['status'] = asset_pack.get('status') or 'ready'
    asset_pack['stage'] = asset_pack.get('stage') or 'stage_1'
    asset_pack['assetFamily'] = family
    asset_pack['states'] = family_assets['states']
    synced['assetPack'] = asset_pack
    return synced


@bp.route('', methods=['GET'])
def get_state():
    data = _sync_plant_profile_from_memory(state_store.load())
    return jsonify({'petData': _normalize_asset_pack_from_profile(data)})


@bp.route('', methods=['POST'])
def set_state():
    body = request.get_json(silent=True) or {}
    data = body.get('petData', body) if isinstance(body, dict) else body
    data = _sync_plant_profile_from_memory(data)
    data = _normalize_asset_pack_from_profile(data)
    saved = state_store.save(data)
    return jsonify({'ok': True, 'petData': saved})


@bp.route('', methods=['PATCH'])
def patch_state():
    body = request.get_json(silent=True) or {}
    fields = body.get('petData', body) if isinstance(body, dict) else {}
    if not isinstance(fields, dict):
        return jsonify({'ok': False, 'error': 'patch body must be object'}), 400
    fields = _sync_plant_profile_from_memory(fields, state_store.load())
    fields = _normalize_asset_pack_from_profile(fields)
    saved = state_store.patch(**fields)
    return jsonify({'ok': True, 'petData': saved})


@bp.route('', methods=['DELETE'])
def delete_state():
    state_store.delete()
    return jsonify({'ok': True})


@bp.route('/events', methods=['GET'])
def stream_events():
    q = sse_broker.subscribe()

    @stream_with_context
    def gen():
        yield from sse_broker.stream(q)

    return Response(gen(), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache',
        'X-Accel-Buffering': 'no',
        'Connection': 'keep-alive',
    })


def init_app(app):
    """主 app.py 调用此函数完成挂载。仅此一次副作用。"""
    app.register_blueprint(bp)
    scheduler.start()
    logger.info(f"[desktop_api] mounted, state file: {STATE_PATH}")
