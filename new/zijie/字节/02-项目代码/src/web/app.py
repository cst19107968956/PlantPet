"""
PlantPet - 植物在说
Flask主应用 + API路由
Agent C 完善版本：接入真实Agent，自动降级，完善错误处理
"""

import os
import uuid
import time
import json
import random
"""
PlantPet - 植物在说
Flask主应用 + API路由
Agent C 完善版本：接入真实Agent，自动降级，完善错误处理
"""

import os
import uuid
import time
import json
import random
import logging
import importlib
from datetime import datetime, timezone
from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename

from config import Config
from chat_memory import ChatMemory
from garden_state import GardenState
from personality_presets import get_default_personality, get_personality_detail, validate_personality
from pet_factory import DEMO_ASSET_FAMILIES, create_pet_manifest, load_manifest, match_demo_asset_family
from agents.vision_agent import VisionAgent
from agents.question_agent import QuestionAgent
from agents.refine_agent import RefineAgent
from agents.persona_agent import PersonaAgent
from agents.chat_agent import ChatAgent
from desktop_api import init_app as init_desktop_api

# 确保日志配置生效
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)
init_desktop_api(app)

# 内存Session存储
# session_id -> {image_path, preliminary, answers, created_at}
sessions = {}

# 允许的图片扩展名（从 settings.json / .env 读取）
ALLOWED_EXTENSIONS = Config.ALLOWED_EXTENSIONS

CARE_CHECKIN_CONFIG = {
    'water': {
        'request_actions': {'water', 'watered', 'watering'},
        'state_field': 'lastWateredAt',
        'response_action': 'watered',
        'thought': '喝到水了，叶子又舒展开了~',
        'advice': '已记录浇水。接下来等表层土干了再浇，避免积水。',
    },
    'fertilize': {
        'request_actions': {'fertilize', 'fertilized', 'fertilizing', 'fertilizer'},
        'state_field': 'lastFertilizedAt',
        'response_action': 'fertilized',
        'thought': '补充到营养啦，感觉更有力气了~',
        'advice': '已记录施肥。近期先观察叶色和新叶，不要连续重肥。',
    },
    'repot': {
        'request_actions': {'repot', 'repotted', 'repotting'},
        'state_field': 'lastRepottedAt',
        'response_action': 'repotted',
        'thought': '新家很舒服，我会慢慢适应的~',
        'advice': '已记录换盆。换盆后先放在散射光处缓苗，暂时避免重肥。',
    },
}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def utc_now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def normalize_care_action(action):
    action_key = (action or '').strip().lower()
    normalized = ChatMemory._normalize_care_action(action_key)
    if normalized in CARE_CHECKIN_CONFIG:
        return normalized
    for key, config in CARE_CHECKIN_CONFIG.items():
        if action_key in config['request_actions']:
            return key
    return ''


def build_care_pet_info(data, state_data):
    state_data = state_data or {}
    plant_profile = data.get('plantProfile') or data.get('plant_profile') or state_data.get('plantProfile')
    return {
        'plant_name': data.get('plant_name') or data.get('plantName') or state_data.get('plantName') or '',
        'pet_name': data.get('pet_name') or data.get('petName') or state_data.get('petName') or '',
        'personality': data.get('personality') or state_data.get('personality') or '',
        'plantProfile': plant_profile if isinstance(plant_profile, dict) else None,
    }


def normalize_pet_asset_fields(pet: dict | None) -> dict | None:
    if not isinstance(pet, dict):
        return pet

    plant_profile = pet.get("plantProfile") if isinstance(pet.get("plantProfile"), dict) else {}
    family = match_demo_asset_family(plant_profile or pet.get("plantName") or "")
    family_assets = DEMO_ASSET_FAMILIES.get(family)
    if not family_assets:
        return pet

    normalized = dict(pet)
    normalized["fallbackPetId"] = family
    normalized["presetId"] = family
    normalized["petType"] = family_assets["displayName"]
    normalized["petImage"] = family_assets["states"]["happy"]

    asset_pack = dict(normalized.get("assetPack") or {})
    asset_pack["status"] = asset_pack.get("status") or "ready"
    asset_pack["stage"] = asset_pack.get("stage") or "stage_1"
    asset_pack["assetFamily"] = family
    asset_pack["states"] = family_assets["states"]
    normalized["assetPack"] = asset_pack
    return normalized


def build_care_state_patch(action, now_iso, state_data, pet_id, pet_info):
    state_data = state_data or {}
    config = CARE_CHECKIN_CONFIG[action]
    history = state_data.get('history') if isinstance(state_data.get('history'), list) else []
    history = list(history)
    history.append({
        'time': now_iso,
        'status': 'happy',
        'thought': config['thought'],
        'advice': config['advice'],
        'image': None,
        'type': 'care',
        'action': config['response_action'],
    })

    care_memory = state_data.get('careMemory') if isinstance(state_data.get('careMemory'), dict) else {}
    care_memory = dict(care_memory)
    care_memory[config['state_field']] = now_iso
    care_memory['lastCareActionAt'] = now_iso
    care_memory['lastCareAction'] = config['response_action']

    patch = {
        'petId': state_data.get('petId') or pet_id,
        'petUuid': state_data.get('petUuid') or pet_id,
        'fallbackPetId': state_data.get('fallbackPetId') or 'greenie',
        'petName': state_data.get('petName') or pet_info.get('pet_name') or '绿萝宝宝',
        'plantName': state_data.get('plantName') or pet_info.get('plant_name') or '绿萝',
        'personality': state_data.get('personality') or pet_info.get('personality') or '治愈',
        'lastStatus': 'happy',
        'lastMood': '开心',
        'lastThought': config['thought'],
        'lastAdvice': config['advice'],
        'lastInteractedAt': now_iso,
        'careMemory': care_memory,
        'history': history[-Config.DESKTOP_HISTORY_LIMIT:],
        config['state_field']: now_iso,
    }
    if isinstance(pet_info.get('plantProfile'), dict):
        patch['plantProfile'] = pet_info['plantProfile']
    return patch


def cleanup_old_sessions():
    """清理超过 session timeout 的 session"""
    now = time.time()
    timeout = Config.SESSION_TIMEOUT
    expired = [sid for sid, data in sessions.items() if now - data.get('created_at', 0) > timeout]
    for sid in expired:
        del sessions[sid]


def get_mock_by_severity():
    """随机选择一个严重程度的Mock数据（用于兜底）"""
    severities = ['healthy', 'mild', 'moderate', 'severe', 'critical']
    # 优先使用 moderate（最常见场景），但随机增加多样性
    weights_map = Config.MOCK_WEIGHTS
    weights = [weights_map.get(s, 10) for s in severities]
    severity = random.choices(severities, weights=weights, k=1)[0]
    module = importlib.import_module(f'mock_data.{severity}')
    return module.MOCK_RESPONSE, module.MOCK_DIAGNOSIS, severity


@app.route('/')
def index():
    """前端主页面"""
    return render_template('index.html')


@app.route('/api/health')
def health():
    """健康检查（增加 API 就绪状态）"""
    return jsonify({
        "status": "ok",
        "timestamp": datetime.now().isoformat(),
        "mock_mode": Config.MOCK_MODE,
        "api_ready": Config.check_api_ready(),
    })


@app.route('/api/analyze', methods=['POST'])
def analyze():
    """
    第一轮：上传图片，返回初步诊断 + 追问
    Input: multipart/form-data: image=图片文件, manual_plant_name=可选手动覆盖的植物名
    Output: {preliminary, need_questions, questions, session_id}
    """
    cleanup_old_sessions()

    if 'image' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image']
    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400

    if not allowed_file(file.filename):
        return jsonify({"error": f"Invalid file type. Allowed: {ALLOWED_EXTENSIONS}"}), 400

    # 保存上传图片
    session_id = str(uuid.uuid4())
    filename = secure_filename(f"{session_id}_{file.filename}")
    image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(image_path)
    logger.info(f"[Analyze] 收到图片: {filename}, session={session_id}")

    # MOCK模式：直接返回预录数据
    if Config.MOCK_MODE:
        from mock_data.moderate import MOCK_RESPONSE
        preliminary = VisionAgent._validate_output(MOCK_RESPONSE['preliminary'].copy())
        sessions[session_id] = {
            'image_path': image_path,
            'preliminary': preliminary,
            'answers': {},
            'created_at': time.time()
        }
        response = MOCK_RESPONSE.copy()
        response['preliminary'] = preliminary
        response['session_id'] = session_id
        logger.info(f"[Analyze] MOCK模式返回 moderate 数据")
        return jsonify(response)

    # 真实链路
    try:
        # Step 1: VisionAgent 分析图片
        preliminary = VisionAgent.analyze(image_path)
        logger.info(f"[Analyze] VisionAgent 完成: {preliminary.get('plant_name')} / {preliminary.get('severity')}")

        # Step 2: QuestionAgent 生成追问
        question_result = QuestionAgent.generate(preliminary)
        logger.info(f"[Analyze] QuestionAgent 完成: need_questions={question_result.get('need_questions')}")

        # 存储 session
        sessions[session_id] = {
            'image_path': image_path,
            'preliminary': preliminary,
            'answers': {},
            'created_at': time.time()
        }

        response = {
            "preliminary": preliminary,
            "need_questions": question_result['need_questions'],
            "questions": question_result['questions'],
            "session_id": session_id
        }
        return jsonify(response)

    except Exception as e:
        logger.error(f"[Analyze] 真实链路异常: {e}", exc_info=True)
        # 自动降级到 Mock
        if Config.AUTO_FALLBACK:
            logger.warning("[Analyze] 自动降级到 Mock 数据")
            mock_resp, _, severity = get_mock_by_severity()
            preliminary = VisionAgent._validate_output(mock_resp['preliminary'].copy())
            sessions[session_id] = {
                'image_path': image_path,
                'preliminary': preliminary,
                'answers': {},
                'created_at': time.time()
            }
            response = mock_resp.copy()
            response['preliminary'] = preliminary
            response['session_id'] = session_id
            response['fallback'] = True
            response['fallback_reason'] = str(e)
            return jsonify(response)
        return jsonify({"error": f"Analysis failed: {str(e)}"}), 500


@app.route('/api/diagnose', methods=['POST'])
def diagnose():
    """
    第二轮：提交回答，返回完整诊断结果
    Input: JSON {session_id, answers: {q1: 'value', q2: 'value'}}
    Output: {success, image_url, diagnosis, persona, treatment}
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid JSON body"}), 400

    session_id = data.get('session_id')
    answers = data.get('answers', {})

    if not session_id or session_id not in sessions:
        return jsonify({"error": "Invalid or expired session"}), 400

    session = sessions[session_id]
    session['answers'] = answers
    logger.info(f"[Diagnose] 收到回答: session={session_id}, answers={answers}")

    # MOCK模式：直接返回预录数据
    if Config.MOCK_MODE:
        from mock_data.moderate import MOCK_DIAGNOSIS
        result = MOCK_DIAGNOSIS.copy()
        diagnosis = result.get('diagnosis', {}).copy()
        diagnosis['petStatus'] = VisionAgent.severity_to_pet_status(diagnosis.get('severity'))
        if session.get('preliminary', {}).get('plantProfile'):
            diagnosis['plantProfile'] = session['preliminary']['plantProfile']
        result['diagnosis'] = diagnosis
        result['image_url'] = f"/static/uploads/{os.path.basename(session['image_path'])}"
        logger.info("[Diagnose] MOCK模式返回 moderate 诊断")
        return jsonify(result)

    # 真实链路
    try:
        # Step 1: RefineAgent 融合诊断
        final_diagnosis = RefineAgent.refine(session['preliminary'], answers)
        final_diagnosis['petStatus'] = VisionAgent.severity_to_pet_status(final_diagnosis.get('severity'))
        if session['preliminary'].get('plantProfile'):
            final_diagnosis['plantProfile'] = session['preliminary']['plantProfile']
        logger.info(f"[Diagnose] RefineAgent 完成: {final_diagnosis.get('diagnosis', '')[:30]}...")

        # Step 1.5: 加载历史记忆上下文
        pet_id = data.get('pet_id') or data.get('petId')  # 前端可传入pet_id
        memory_context = None
        if pet_id:
            ChatMemory.record_visit(pet_id)
            memory_context = ChatMemory.get_memory_context(pet_id)
            logger.info(f"[Diagnose] 加载记忆: pet={pet_id}, time_since={memory_context.get('time_since')}")

        # Step 2: PersonaAgent 生成文案（注入历史记忆）
        persona = PersonaAgent.generate(final_diagnosis, memory_context)
        logger.info(f"[Diagnose] PersonaAgent 完成: mood={persona.get('mood')}")

        # Step 3: 保存诊断历史（如果提供了pet_id）
        memory_result = None
        if pet_id:
            try:
                memory_result = ChatMemory.record_diagnosis(
                    pet_id=pet_id,
                    diagnosis_data=final_diagnosis,
                    persona_data=persona
                )
                if memory_result and memory_result.get('plant_profile'):
                    final_diagnosis['plantProfile'] = memory_result['plant_profile']
                logger.info(f"[Diagnose] 已保存诊断历史: pet={pet_id}")
            except Exception as mem_err:
                logger.warning(f"[Diagnose] 保存历史失败: {mem_err}")

        # 构造响应
        result = {
            "success": True,
            "image_url": f"/static/uploads/{os.path.basename(session['image_path'])}",
            "diagnosis": final_diagnosis,
            "persona": {
                "mood": persona.get('mood', '委屈'),
                "monologue": persona.get('monologue', ''),
                "catchphrase": persona.get('catchphrase', ''),
            },
            "treatment": persona.get('treatment', {}),
        }
        if memory_context and memory_context.get('time_since'):
            result['time_since'] = memory_context['time_since']
        return jsonify(result)

    except Exception as e:
        logger.error(f"[Diagnose] 真实链路异常: {e}", exc_info=True)
        # 自动降级到 Mock
        if Config.AUTO_FALLBACK:
            logger.warning("[Diagnose] 自动降级到 Mock 数据")
            _, mock_diag, severity = get_mock_by_severity()
            result = mock_diag.copy()
            diagnosis = result.get('diagnosis', {}).copy()
            diagnosis['petStatus'] = VisionAgent.severity_to_pet_status(diagnosis.get('severity'))
            if session.get('preliminary', {}).get('plantProfile'):
                diagnosis['plantProfile'] = session['preliminary']['plantProfile']
            result['diagnosis'] = diagnosis
            result['image_url'] = f"/static/uploads/{os.path.basename(session['image_path'])}"
            result['fallback'] = True
            result['fallback_reason'] = str(e)
            return jsonify(result)
        return jsonify({"error": f"Diagnosis failed: {str(e)}"}), 500


@app.route('/api/pet/<pet_id>/visit', methods=['POST'])
def pet_visit(pet_id):
    """
    记录用户访问某个精灵，返回上次访问时间和历史记忆
    Input: JSON {plant_name, pet_name, personality}
    Output: {last_visit_at, visit_count, time_since, history_summary}
    """
    data = request.get_json() or {}
    pet_info = {
        'plant_name': data.get('plant_name', ''),
        'pet_name': data.get('pet_name', ''),
        'personality': data.get('personality', '')
    }

    try:
        result = ChatMemory.record_visit(pet_id, pet_info)
        logger.info(f"[Visit] pet={pet_id}, time_since={result.get('time_since')}, visits={result.get('visit_count')}")
        return jsonify(result)
    except Exception as e:
        logger.error(f"[Visit] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/pet/<pet_id>/history', methods=['GET'])
def pet_history(pet_id):
    """
    获取某个精灵的对话/诊断历史
    Query: ?limit=50
    Output: {pet_id, pet_name, plant_name, visit_count, last_visit_at, time_since, conversations}
    """
    limit = request.args.get('limit', 50, type=int)
    try:
        result = ChatMemory.get_history(pet_id, limit=limit)
        return jsonify(result)
    except Exception as e:
        logger.error(f"[History] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/pet/<pet_id>/chat', methods=['POST'])
def pet_chat(pet_id):
    """
    用户与精灵自由对话（LLM驱动，角色扮演）
    Input: JSON {message, pet_name?, plant_name?, personality?}
    Output: {reply, mood, action, time_since, visit_count}
    """
    data = request.get_json()
    if not data or not data.get('message'):
        return jsonify({"error": "message is required"}), 400

    user_message = data.get('message', '').strip()

    try:
        # 1. 记录访问获取记忆上下文
        pet_info_from_request = {
            'plant_name': data.get('plant_name', ''),
            'pet_name': data.get('pet_name', ''),
            'personality': data.get('personality', ''),
        }
        mem = ChatMemory.record_visit(pet_id, pet_info_from_request)
        memory_context = ChatMemory.get_memory_context(pet_id)

        # 2. 获取宠物信息（优先用请求传入的， fallback 到记忆库）
        pet_info = ChatMemory.get_pet_info(pet_id)
        pet_name = data.get('pet_name') or pet_info.get('pet_name') or '小植物'
        plant_name = data.get('plant_name') or pet_info.get('plant_name') or '植物'
        personality = data.get('personality') or pet_info.get('personality') or ''

        # 如果没有性格，根据植物名称推断默认性格
        if not personality:
            personality = get_default_personality(plant_name)
        personality = validate_personality(personality)
        personality_detail = get_personality_detail(personality)

        # 3. 获取当前植物状态（从 desktop_api state_store，自动规范化旧状态名）
        status = 'happy'
        mood = '开心'
        try:
            from desktop_api import state_store as _state_store
            state_data = _state_store.load()
            if state_data and state_data.get('petId') == pet_id:
                status = state_data.get('lastStatus', 'happy')
                mood = state_data.get('lastMood', '开心')
        except Exception as state_err:
            logger.debug(f"[Chat] 读取状态失败: {state_err}")

        # 4. 获取对话历史
        conversation_history = ChatMemory.get_chat_history(pet_id, max_rounds=10)

        # 5. 调用 ChatAgent 生成回复
        result = ChatAgent.chat(
            user_message=user_message,
            pet_name=pet_name,
            plant_name=plant_name,
            personality=personality,
            personality_detail=personality_detail,
            status=status,
            mood=mood,
            memory_context=memory_context,
            conversation_history=conversation_history,
        )

        # 6. 保存对话到记忆
        ChatMemory.record_chat(pet_id, user_message, result.get('reply', ''))

        logger.info(f"[Chat] pet={pet_id}, mood={result.get('mood')}, reply={result.get('reply', '')[:40]}...")

        return jsonify({
            "reply": result.get('reply', ''),
            "mood": result.get('mood', ''),
            "action": result.get('action', ''),
            "time_since": mem.get('time_since'),
            "visit_count": mem.get('visit_count', 0),
            "personality": personality,
        })
    except Exception as e:
        logger.error(f"[Chat] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/pet/<pet_id>/info', methods=['GET'])
def pet_info(pet_id):
    """
    获取精灵的当前信息（用于桌宠初始化对话）
    Output: {pet_id, pet_name, plant_name, personality, visit_count, time_since}
    """
    try:
        info = ChatMemory.get_pet_info(pet_id)
        info['time_since'] = ChatMemory.get_time_since_text(info.get('last_visit_at'))
        # 如果没有性格，推断默认性格
        if not info.get('personality'):
            info['personality'] = get_default_personality(info.get('plant_name', ''))
        info['personality_detail'] = get_personality_detail(info['personality'])
        return jsonify(info)
    except Exception as e:
        logger.error(f"[PetInfo] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/pet/<pet_id>/record', methods=['POST'])
def pet_record(pet_id):
    """
    前端完成分析后，将诊断结果记录到后端历史
    Input: JSON {
        plant_name, pet_name, personality,
        diagnosis: {severity, diagnosis, symptoms, causes, ...},
        persona: {mood, monologue, catchphrase, treatment}
    }
    Output: {success, recorded_at}
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Invalid JSON body"}), 400

    diagnosis_data = data.get('diagnosis', {})
    persona_data = data.get('persona', {})
    pet_info = {
        'plant_name': data.get('plant_name', ''),
        'pet_name': data.get('pet_name', ''),
        'personality': data.get('personality', '')
    }

    try:
        # 记录访问
        ChatMemory.record_visit(pet_id, pet_info)

        # 记录诊断
        memory_result = ChatMemory.record_diagnosis(pet_id, diagnosis_data, persona_data, pet_info)

        logger.info(f"[Record] 已记录诊断: pet={pet_id}")
        return jsonify({
            "success": True,
            "recorded_at": memory_result.get('recorded_at') if memory_result else datetime.now().isoformat(),
            "plantProfile": memory_result.get('plant_profile') if memory_result else None
        })
    except Exception as e:
        logger.error(f"[Record] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/care/checkin', methods=['POST'])
def care_checkin():
    """
    无照片养护打卡：写入 ChatMemory，更新桌宠状态，并通过 state_store listener 触发 SSE。
    Input: JSON {action: "watered" | "fertilized" | "repotted", note?, pet_id?}
    Output: {success, action, recorded_at, petData}
    """
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    action = normalize_care_action(data.get('action') or data.get('type'))
    if not action:
        return jsonify({"error": "Unsupported care action"}), 400

    try:
        from desktop_api import state_store as _state_store

        state_data = _state_store.load() or {}
        pet_id = (
            data.get('pet_id') or data.get('petId') or
            state_data.get('petUuid') or state_data.get('petId') or 'greenie'
        )
        now_iso = utc_now_iso()
        note = str(data.get('note') or '').strip()
        pet_info = build_care_pet_info(data, state_data)

        memory_result = ChatMemory.record_care_action(
            pet_id=pet_id,
            action=action,
            note=note,
            pet_info=pet_info,
            occurred_at=now_iso,
        )

        patch = build_care_state_patch(action, now_iso, state_data, pet_id, pet_info)
        if memory_result.get('plant_profile'):
            patch['plantProfile'] = memory_result['plant_profile']
        saved_state = _state_store.patch(**patch)
        response_action = CARE_CHECKIN_CONFIG[action]['response_action']

        logger.info(f"[CareCheckin] pet={pet_id}, action={response_action}")
        return jsonify({
            "success": True,
            "action": response_action,
            "petId": pet_id,
            "recorded_at": now_iso,
            "careRecord": memory_result.get('record'),
            "plantProfile": memory_result.get('plant_profile'),
            "petData": saved_state,
        })
    except Exception as e:
        logger.error(f"[CareCheckin] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/pet/<pet_id>/delete', methods=['POST', 'DELETE'])
def delete_pet_route(pet_id):
    """
    删除指定精灵的所有记录
    """
    try:
        deleted = ChatMemory.delete_pet(pet_id)
        if deleted:
            return jsonify({"success": True, "message": "Pet deleted"})
        return jsonify({"success": True, "message": "Pet not found"})
    except Exception as e:
        logger.error(f"[Delete] 异常: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/mock/<severity>', methods=['GET'])
def get_mock(severity):
    """
    获取指定严重程度的Mock数据（用于前端开发测试）
    severity: healthy | mild | moderate | severe | critical
    """
    try:
        module = importlib.import_module(f'mock_data.{severity}')
        return jsonify({
            "severity": severity,
            "analyze": module.MOCK_RESPONSE,
            "diagnose": module.MOCK_DIAGNOSIS
        })
    except ImportError:
        return jsonify({"error": f"Mock data for '{severity}' not found"}), 404


@app.route('/api/config', methods=['GET'])
def get_config():
    """获取前端可用配置"""
    return jsonify(Config.to_frontend_dict())


@app.route('/api/garden/state', methods=['GET', 'POST'])
def garden_state():
    """庭院前端状态同步接口"""
    if request.method == 'GET':
        return jsonify(GardenState.load_state())
    else:
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "Invalid JSON body"}), 400
        if isinstance(data.get("pets"), list):
            data = dict(data)
            data["pets"] = [normalize_pet_asset_fields(pet) for pet in data["pets"]]
        
        success = GardenState.save_state(data)
        if success:
            try:
                from desktop_api import state_store as _desktop_store
                current_id = data.get("currentPetId")
                pets = data.get("pets", [])
                pet = next((p for p in pets if p.get("id") == current_id), None) if pets else None
                if pet:
                    has_custom = bool(pet.get("assetPack") and pet["assetPack"].get("manifestUrl"))
                    desktop_pet = {
                        "petId": pet.get("id") if has_custom else (pet.get("presetId") or pet.get("id")),
                        "petUuid": pet.get("petUuid") or pet.get("id"),
                        "fallbackPetId": pet.get("fallbackPetId") or pet.get("presetId") or "greenie",
                        "petName": pet.get("petName"),
                        "personality": pet.get("personality"),
                        "petType": pet.get("petType") or "",
                        "plantName": pet.get("plantName") or "",
                        "plantProfile": pet.get("plantProfile"),
                        "assetPack": pet.get("assetPack"),
                        "lastStatus": pet.get("lastStatus") or "happy",
                        "lastThought": pet.get("lastThought") or "",
                        "petImage": pet.get("petImage") or "",
                        "history": pet.get("history") or []
                    }
                    _desktop_store.save(desktop_pet)
            except Exception as e:
                logger.warning(f"Failed to sync to desktop: {e}")
            return jsonify({"success": True})
        return jsonify({"error": "Failed to save state"}), 500


@app.route('/api/pets/generate', methods=['POST'])
def generate_pet():
    """
    Stage 1 专属 pet 生成：不调图像模型，只生成 manifest 并引用 demo 资产族。
    Input: {plantProfile, petName/name, personality, mainColor?}
    Output: {success, petUuid, manifestUrl, manifest, petData}
    """
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid JSON body"}), 400

    plant_profile = data.get('plantProfile') or data.get('plant_profile') or {}
    pet_name = (data.get('petName') or data.get('name') or '').strip()
    if not pet_name:
        return jsonify({"error": "petName is required"}), 400

    plant_name = ''
    if isinstance(plant_profile, dict):
        plant_name = plant_profile.get('plantName') or plant_profile.get('plant_name') or ''
    personality = data.get('personality') or get_default_personality(plant_name)

    try:
        result = create_pet_manifest(
            plant_profile=plant_profile if isinstance(plant_profile, dict) else {},
            pet_name=pet_name,
            personality=personality,
            main_color=data.get('mainColor') or data.get('main_color'),
        )
        logger.info(
            "[PetFactory] created %s family=%s plant=%s",
            result.get('petUuid'),
            result.get('assetFamily'),
            plant_name,
        )
        return jsonify(result)
    except Exception as e:
        logger.error(f"[PetFactory] 生成失败: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@app.route('/api/pets/<pet_uuid>/manifest', methods=['GET'])
def get_pet_manifest(pet_uuid):
    """读取专属 pet manifest。静态路径也可直接访问，这个接口用于显式 API 读取。"""
    manifest = load_manifest(pet_uuid)
    if manifest is None:
        return jsonify({"error": "manifest not found"}), 404
    return jsonify(manifest)


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(e):
    logger.error(f"[Server] 500错误: {e}", exc_info=True)
    return jsonify({"error": "Internal server error"}), 500


def cleanup_old_files(max_age_days=None, max_files=None):
    max_age_days = max_age_days if max_age_days is not None else Config.CLEANUP_MAX_AGE_DAYS
    max_files = max_files if max_files is not None else Config.CLEANUP_MAX_FILES
    """
    清理过期的上传图片和音频文件
    - 删除超过 max_age_days 天的文件
    - 如果文件总数超过 max_files，删除最旧的文件
    """
    folders = [Config.UPLOAD_FOLDER]
    now = time.time()
    deleted = 0

    for folder in folders:
        if not os.path.exists(folder):
            continue
        files = []
        for f in os.listdir(folder):
            path = os.path.join(folder, f)
            if os.path.isfile(path):
                files.append((path, os.path.getmtime(path)))

        # 按修改时间排序（最旧的在前）
        files.sort(key=lambda x: x[1])

        # 删除过期文件
        for path, mtime in files:
            if now - mtime > max_age_days * 86400:
                try:
                    os.remove(path)
                    deleted += 1
                except OSError:
                    pass

        # 如果仍然太多，删除最旧的
        remaining = [f for f in files if os.path.exists(f[0])]
        while len(remaining) > max_files:
            path = remaining.pop(0)[0]
            try:
                os.remove(path)
                deleted += 1
            except OSError:
                pass

    if deleted > 0:
        logger.info(f"[Cleanup] 清理了 {deleted} 个过期文件")


if __name__ == '__main__':
    # 确保上传目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    # 启动时清理过期文件
    cleanup_old_files()

    api_status = Config.check_api_ready()
    print("[PlantPet] Starting...")
    print(f"   Mock mode: {Config.MOCK_MODE}")
    print(f"   Auto fallback: {Config.AUTO_FALLBACK}")
    print(f"   API ready: {api_status}")
    print(f"   Upload folder: {app.config['UPLOAD_FOLDER']}")
    app.run(host=Config.FLASK_HOST, port=Config.FLASK_PORT, debug=Config.FLASK_DEBUG)
