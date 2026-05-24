"""
PlantWhisper - 植物在说
Flask主应用 + API路由
Agent C 完善版本：接入真实Agent，自动降级，完善错误处理
"""

import os
import sys
import uuid
import time
import random
import logging
from datetime import datetime
from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename

from config import Config
from agents.vision_agent import VisionAgent
from agents.question_agent import QuestionAgent
from agents.refine_agent import RefineAgent
from agents.persona_agent import PersonaAgent
from agents.tts_agent import TTSAgent

# 确保日志配置生效
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config.from_object(Config)

# 内存Session存储
# session_id -> {image_path, preliminary, answers, created_at}
sessions = {}

# 允许的图片扩展名
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def cleanup_old_sessions():
    """清理超过30分钟的session"""
    now = time.time()
    expired = [sid for sid, data in sessions.items() if now - data.get('created_at', 0) > 1800]
    for sid in expired:
        del sessions[sid]


def get_mock_by_severity():
    """随机选择一个严重程度的Mock数据（用于兜底）"""
    severities = ['healthy', 'mild', 'moderate', 'severe', 'critical']
    # 优先使用 moderate（最常见场景），但随机增加多样性
    weights = [5, 15, 40, 25, 15]
    severity = random.choices(severities, weights=weights, k=1)[0]
    import importlib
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
    Input: multipart/form-data: image=图片文件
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
        sessions[session_id] = {
            'image_path': image_path,
            'preliminary': MOCK_RESPONSE['preliminary'],
            'answers': {},
            'created_at': time.time()
        }
        response = MOCK_RESPONSE.copy()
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
            sessions[session_id] = {
                'image_path': image_path,
                'preliminary': mock_resp['preliminary'],
                'answers': {},
                'created_at': time.time()
            }
            response = mock_resp.copy()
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
    Output: {success, image_url, diagnosis, persona, treatment, audio_url}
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
        result['image_url'] = f"/static/uploads/{os.path.basename(session['image_path'])}"
        logger.info("[Diagnose] MOCK模式返回 moderate 诊断")
        return jsonify(result)

    # 真实链路
    try:
        # Step 1: RefineAgent 融合诊断
        final_diagnosis = RefineAgent.refine(session['preliminary'], answers)
        logger.info(f"[Diagnose] RefineAgent 完成: {final_diagnosis.get('diagnosis', '')[:30]}...")

        # Step 2: PersonaAgent 生成文案
        persona = PersonaAgent.generate(final_diagnosis)
        logger.info(f"[Diagnose] PersonaAgent 完成: mood={persona.get('mood')}")

        # Step 3: TTSAgent 合成语音
        monologue = persona.get('monologue', '')
        mood = persona.get('mood', '委屈')
        audio_url = ""
        if monologue:
            audio_url = TTSAgent.synthesize(monologue, mood)
            if audio_url:
                logger.info(f"[Diagnose] TTS 合成成功: {audio_url}")
            else:
                logger.warning("[Diagnose] TTS 合成失败，返回空音频链接")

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
            "audio_url": audio_url,
        }
        return jsonify(result)

    except Exception as e:
        logger.error(f"[Diagnose] 真实链路异常: {e}", exc_info=True)
        # 自动降级到 Mock
        if Config.AUTO_FALLBACK:
            logger.warning("[Diagnose] 自动降级到 Mock 数据")
            _, mock_diag, severity = get_mock_by_severity()
            result = mock_diag.copy()
            result['image_url'] = f"/static/uploads/{os.path.basename(session['image_path'])}"
            result['fallback'] = True
            result['fallback_reason'] = str(e)
            return jsonify(result)
        return jsonify({"error": f"Diagnosis failed: {str(e)}"}), 500


@app.route('/api/mock/<severity>', methods=['GET'])
def get_mock(severity):
    """
    获取指定严重程度的Mock数据（用于前端开发测试）
    severity: healthy | mild | moderate | severe | critical
    """
    import importlib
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


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(e):
    logger.error(f"[Server] 500错误: {e}", exc_info=True)
    return jsonify({"error": "Internal server error"}), 500


if __name__ == '__main__':
    # 确保上传目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['AUDIO_FOLDER'], exist_ok=True)

    api_status = Config.check_api_ready()
    print(f"🌿 PlantWhisper starting...")
    print(f"   Mock mode: {Config.MOCK_MODE}")
    print(f"   Auto fallback: {Config.AUTO_FALLBACK}")
    print(f"   API ready: {api_status}")
    print(f"   Upload folder: {app.config['UPLOAD_FOLDER']}")
    print(f"   Audio folder: {app.config['AUDIO_FOLDER']}")
    app.run(host='0.0.0.0', port=5000, debug=True)
