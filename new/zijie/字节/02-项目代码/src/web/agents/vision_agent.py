"""
Vision Agent - 视觉识别Agent
职责：识别植物品种 + 判断病虫害
Agent C 实现版本：支持字节火山 / Doubao / GPT-4o等

2026-05-23 修改记录：
- 新增 _encode_image() 图片压缩逻辑：等比缩略到 1024px、JPEG quality=85、修正 EXIF 旋转
- image_url 显式声明 detail="high"，便于后续根据场景切换
- 压缩失败时自动回退到原图 base64 编码
"""

import os
import io
import base64
import logging
import re
from config import Config
from .llm_client import LLMClient

logger = logging.getLogger(__name__)


class VisionAgent:
    """视觉诊断Agent"""

    SYSTEM_PROMPT_PATH = os.path.join(
        os.path.dirname(__file__), 'prompts', 'vision_system.md'
    )
    SEVERITY_STATUS_MAP = {
        '健康': 'happy',
        '轻微': 'sick',
        '中等': 'sick',
        '严重': 'dying',
        '危重': 'dying',
        'healthy': 'happy',
        'mild': 'sick',
        'moderate': 'sick',
        'severe': 'dying',
        'critical': 'dying',
    }

    @classmethod
    def analyze(cls, image_path: str) -> dict:
        """
        分析植物图片，返回结构化诊断结果

        Args:
            image_path: 图片文件路径

        Returns:
            结构化诊断字典
        """
        # 1. 编码图片
        try:
            base64_image = cls._encode_image(image_path)
        except Exception as e:
            logger.error(f"[Vision] 图片编码失败: {e}")
            return cls._fallback_response("图片读取失败")

        # 2. 加载 System Prompt
        system_prompt = cls._load_system_prompt()

        # 3. 构造视觉模型消息（OpenAI 兼容格式）
        # 根据配置决定是否发送 detail 参数（某些中转站/Qwen-VL 不支持 detail）
        image_url_dict = {"url": f"data:image/jpeg;base64,{base64_image}"}
        if Config.VISION_DETAIL:
            image_url_dict["detail"] = Config.VISION_DETAIL
        
        messages = [
            {"role": "system", "content": system_prompt or "你是一位专业的植物病理学家和园艺专家。"},
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": (
                            "请仔细观察这张植物照片，基于可见的形态特征识别植物品种，并如实判断健康状况。"
                            "**重要提醒**："
                            "1. 如果无法从照片中确定植物品种，必须写\"无法确定\"，严禁猜测为绿萝或其他常见植物。"
                            "2. 如果植物看起来健康，必须直接判定为健康，severity填\"健康\"，严禁编造病症。"
                            "3. 必须按要求的 JSON 格式输出，不要包含任何解释性文字。"
                        ),
                    },
                    {
                        "type": "image_url",
                        "image_url": image_url_dict,
                    },
                ],
            },
        ]

        # 4. 调用视觉大模型
        content = LLMClient.chat_completion_with_image(
            messages=messages,
            model=Config.get_llm_config(Config.VISION_PROVIDER, is_vision=True)['model'],
            provider=Config.VISION_PROVIDER,
            temperature=0.2,
            max_tokens=2048,
            timeout=Config.LLM_TIMEOUT,
            max_retries=Config.LLM_MAX_RETRIES,
        )

        if content is None:
            logger.warning("[Vision] 视觉模型调用失败，返回兜底数据")
            return cls._fallback_response("模型调用失败")

        # 5. 提取 JSON
        result = LLMClient.extract_json(content)
        if result is None:
            logger.warning("[Vision] 无法解析模型返回的 JSON，尝试文本提取")
            # 尝试从文本中手动提取关键信息
            result = cls._parse_from_text(content)

        # 6. 验证并补全字段
        result = cls._validate_output(result)
        
        # 7. 后处理：检查是否出现"绿萝偏见"
        result = cls._check_green_pothos_bias(result)
        
        # 8. 后处理：低置信度但有候选时，自动选择最佳推测
        result = cls._enhance_uncertain_result(result)

        # 9. 派生 plantProfile 与 petStatus，供后续 pet 生成和桌宠状态使用
        result = cls._ensure_derived_fields(result)
        
        logger.info(f"[Vision] 诊断完成: {result.get('plant_name')} / {result.get('severity')} / 置信度{result.get('confidence')}")
        return result

    @classmethod
    def _encode_image(cls, image_path: str, max_size: int = 1024, quality: int = 85) -> str:
        """将图片压缩后转换为 base64 字符串

        Args:
            image_path: 图片文件路径
            max_size: 缩略图最长边尺寸(默认1024px)
            quality: JPEG 压缩质量(默认85)
        """
        try:
            from PIL import Image
            with Image.open(image_path) as img:
                # 转换为 RGB(去除通道透明图片如PNG的透明层)
                if img.mode in ('RGBA', 'P'):
                    img = img.convert('RGB')

                # 读取 EXIF 方向信息，防止压缩后图片旋转
                try:
                    exif = img._getexif()
                    if exif:
                        orientation = exif.get(274)  # 274 = Orientation
                        rotate_map = {3: 180, 6: 270, 8: 90}
                        if orientation in rotate_map:
                            img = img.rotate(rotate_map[orientation], expand=True)
                except Exception:
                    pass

                # 等比例压缩，防止失真。叶片和病斑识别1024px足够
                img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

                buffer = io.BytesIO()
                img.save(buffer, format='JPEG', quality=quality, optimize=True)
                return base64.b64encode(buffer.getvalue()).decode('utf-8')
        except ImportError:
            logger.warning("[Vision] Pillow 未安装，回退原图 base64 编码")
            with open(image_path, 'rb') as f:
                return base64.b64encode(f.read()).decode('utf-8')
        except Exception as e:
            logger.error(f"[Vision] 图片压缩失败: {e}，回退原图 base64 编码")
            with open(image_path, 'rb') as f:
                return base64.b64encode(f.read()).decode('utf-8')

    @classmethod
    def _load_system_prompt(cls) -> str:
        """加载 System Prompt"""
        if os.path.exists(cls.SYSTEM_PROMPT_PATH):
            with open(cls.SYSTEM_PROMPT_PATH, 'r', encoding='utf-8') as f:
                return f.read()
        return ""

    @classmethod
    def _check_green_pothos_bias(cls, result: dict) -> dict:
        """
        检查并修正模型的'绿萝偏见'。
        某些视觉模型倾向于将不确定的植物识别为绿萝。
        当置信度不高且识别为绿萝时，降低置信度并提示不确定。
        """
        plant_name = result.get('plant_name', '')
        confidence = result.get('confidence', 0)
        
        # 如果识别为绿萝但置信度不够高，标记为推测
        if '绿萝' in plant_name and confidence < 0.7 and '推测' not in plant_name:
            logger.warning(f"[Vision] 检测到可能的绿萝偏见（confidence={confidence}），标记为推测")
            result['plant_name'] = '绿萝（推测）'
            result['plant_name_en'] = 'Epipremnum aureum (uncertain)'
            result['plant_profile'] = '叶片特征与绿萝相似，但照片信息不足以完全确认品种'
            result['confidence'] = min(confidence, 0.65)
            if not result.get('uncertainty_reason'):
                result['uncertainty_reason'] = '置信度偏低，存在误判为绿萝的可能'
        
        return result

    @classmethod
    def _enhance_uncertain_result(cls, result: dict) -> dict:
        """
        增强不确定结果：当后选列表存在时自动选取最佳候选。
        规则：相似度 >= 0.7 直接判定，0.4-0.7 标记为猜测。
        """
        plant_name = result.get('plant_name', '')
        confidence = result.get('confidence', 0)
        candidates = result.get('likely_candidates', [])

        # 如果已确认为"无法确认"且没有候选，保留原因
        if plant_name == '无法确认' and not candidates:
            return result

        # 如果为"无法确认"且有候选，选取最佳候选
        if plant_name == '无法确认' and candidates:
            best = max(candidates, key=lambda x: x.get('similarity', 0))
            best_name = best.get('name', '未知')
            best_sim = best.get('similarity', 0)

            if best_sim >= 0.7:
                # 高置信度：>= 70% 直接判定，不加"猜测"
                logger.info(f"[Vision] 高置信度直接判定: '{best_name}' (相似度{best_sim:.2f})")
                result['plant_name'] = best_name
                result['plant_name_en'] = best_name
                result['confidence'] = max(confidence, best_sim)
                result['uncertainty_reason'] = ""
                result['improvement_suggestions'] = []
            elif best_sim >= 0.4:
                # 中等置信度：标记为猜测，保留提示
                logger.info(f"[Vision] 低置信度猜测: '{best_name}(猜测)' (相似度{best_sim:.2f})")
                result['plant_name'] = f"{best_name}(猜测)"
                result['plant_name_en'] = f"{best_name} (uncertain)"
                result['confidence'] = max(confidence, best_sim * 0.9)
                if not result.get('uncertainty_reason'):
                    result['uncertainty_reason'] = f"根据可见特征推测为{best_name}，但置信度不足"

        return result

    @classmethod
    def severity_to_pet_status(cls, severity: str) -> str:
        """Map health severity to the canonical desktop pet status."""
        text = str(severity or '').strip().lower()
        if text in cls.SEVERITY_STATUS_MAP:
            return cls.SEVERITY_STATUS_MAP[text]
        if '危重' in text or re.search(r'\bcritical\b', text):
            return 'dying'
        if '严重' in text or re.search(r'\bsevere\b', text):
            return 'dying'
        if '中等' in text or re.search(r'\bmoderate\b', text):
            return 'sick'
        if '轻微' in text or re.search(r'\bmild\b', text):
            return 'sick'
        if '健康' in text or re.search(r'\bhealthy\b', text):
            return 'happy'
        return 'sick'

    @classmethod
    def _ensure_derived_fields(cls, result: dict) -> dict:
        """Ensure the output includes fields required by pet generation."""
        result['petStatus'] = cls.severity_to_pet_status(result.get('severity'))
        result['plantProfile'] = cls._build_plant_profile(result)
        return result

    @classmethod
    def _build_plant_profile(cls, result: dict) -> dict:
        """Normalize model-supplied plantProfile, with fallback from legacy fields."""
        source = result.get('plantProfile')
        if not isinstance(source, dict):
            source = {}

        plant_name = (
            result.get('plant_name') or result.get('plantName') or
            source.get('plantName') or source.get('plant_name') or '无法确定'
        )
        confidence = cls._coerce_confidence(
            result.get('confidence') if result.get('confidence') is not None else source.get('confidence')
        )
        leaf_shape = (
            source.get('leafShape') or source.get('leaf_shape') or
            result.get('leafShape') or result.get('leaf_shape') or
            cls._infer_leaf_shape(result) or '未知'
        )
        main_color = cls._normalize_hex_color(
            source.get('mainColor') or source.get('mainColor(hex)') or
            source.get('main_color') or result.get('mainColor') or
            result.get('mainColor(hex)') or result.get('main_color')
        )
        pot_color = (
            source.get('potColor') or source.get('pot_color') or
            result.get('potColor') or result.get('pot_color') or '未见盆器'
        )

        traits = source.get('visibleTraits') or source.get('visible_traits') or result.get('visibleTraits')
        if not traits:
            traits = result.get('symptoms') or result.get('observed_features') or []

        return {
            "plantName": str(plant_name).strip() or '无法确定',
            "confidence": confidence,
            "leafShape": str(leaf_shape).strip() or '未知',
            "mainColor": main_color,
            "potColor": str(pot_color).strip() or '未见盆器',
            "visibleTraits": cls._clean_string_list(traits),
        }

    @staticmethod
    def _coerce_confidence(value) -> float:
        """Coerce numeric/string confidence values into 0.0-1.0."""
        try:
            if isinstance(value, (int, float)):
                confidence = float(value)
            elif isinstance(value, str):
                match = re.search(r'\d+(?:\.\d+)?', value)
                if not match:
                    return 0.0
                confidence = float(match.group(0))
                if '%' in value or confidence > 1:
                    confidence = confidence / 100
            else:
                return 0.0
        except (TypeError, ValueError):
            return 0.0
        return max(0.0, min(1.0, confidence))

    @staticmethod
    def _normalize_hex_color(value, default: str = '#6b7280') -> str:
        """Return a valid #RRGGBB color for pet generation."""
        if not value:
            return default
        text = str(value).strip()
        if re.fullmatch(r'#?[0-9a-fA-F]{6}', text):
            return text if text.startswith('#') else f'#{text}'
        if re.fullmatch(r'#?[0-9a-fA-F]{3}', text):
            raw = text[1:] if text.startswith('#') else text
            return '#' + ''.join(ch * 2 for ch in raw)

        color_aliases = {
            '深绿': '#166534',
            '浅绿': '#86efac',
            '黄绿': '#84cc16',
            '绿色': '#4caf50',
            '绿': '#4caf50',
            '黄色': '#facc15',
            '黄': '#facc15',
            '棕色': '#92400e',
            '棕': '#92400e',
            '红色': '#ef4444',
            '红': '#ef4444',
            '紫色': '#a855f7',
            '紫': '#a855f7',
            '白色': '#f8fafc',
            '白': '#f8fafc',
            '灰色': '#6b7280',
            '灰': '#6b7280',
            'green': '#4caf50',
            'dark green': '#166534',
            'light green': '#86efac',
            'yellow green': '#84cc16',
            'yellow': '#facc15',
            'brown': '#92400e',
            'red': '#ef4444',
            'purple': '#a855f7',
            'white': '#f8fafc',
            'gray': '#6b7280',
            'grey': '#6b7280',
        }
        lower_text = text.lower()
        for name, hex_color in color_aliases.items():
            if name in lower_text:
                return hex_color
        return default

    @staticmethod
    def _clean_string_list(value) -> list:
        """Normalize list-like values into a short string array."""
        if value is None:
            return []
        if isinstance(value, str):
            items = re.split(r'[、,，;；\n]+', value)
        elif isinstance(value, list):
            items = value
        else:
            items = [value]

        cleaned = []
        for item in items:
            if isinstance(item, dict):
                item = item.get('trait') or item.get('name') or item.get('text') or item.get('description') or ''
            text = str(item).strip()
            if text:
                cleaned.append(text)
        return cleaned[:8]

    @staticmethod
    def _infer_leaf_shape(result: dict) -> str:
        """Infer a simple leaf shape label from observed text when the model omits it."""
        text = ' '.join(
            [str(result.get('plant_profile', '')), str(result.get('diagnosis', ''))] +
            [str(item) for item in result.get('observed_features', [])]
        )
        leaf_shapes = [
            '心形', '卵形', '椭圆形', '披针形', '掌状', '剑形', '圆形',
            '带形', '裂叶', '针状', '莲座状', '肉质'
        ]
        for shape in leaf_shapes:
            if shape in text:
                return f'{shape}叶' if not shape.endswith(('叶', '状')) else shape
        return '未知'

    @classmethod
    def _validate_output(cls, result: dict) -> dict:
        """验证并补全输出字段"""
        if not isinstance(result, dict):
            result = {}
        required_fields = [
            'plant_name', 'plant_name_en', 'plant_profile', 'symptoms',
            'severity', 'diagnosis', 'causes', 'confidence',
            'seasonal_context', 'growth_stage'
        ]
        for field in required_fields:
            if field not in result:
                if field == 'confidence':
                    result[field] = 0.0
                elif field == 'causes' or field == 'symptoms':
                    result[field] = []
                else:
                    result[field] = "未知"

        result['confidence'] = cls._coerce_confidence(result.get('confidence'))
        if result['confidence'] == 0.0 and isinstance(result.get('plantProfile'), dict):
            result['confidence'] = cls._coerce_confidence(result['plantProfile'].get('confidence'))
        
        # 新增字段验证与补全
        if 'observed_features' not in result or not isinstance(result['observed_features'], list):
            result['observed_features'] = []
        if 'likely_candidates' not in result or not isinstance(result['likely_candidates'], list):
            result['likely_candidates'] = []
        if 'uncertainty_reason' not in result:
            result['uncertainty_reason'] = ""
        if 'improvement_suggestions' not in result or not isinstance(result['improvement_suggestions'], list):
            result['improvement_suggestions'] = []
        
        # 确保 improvement_suggestions 每项有正确结构
        cleaned_suggestions = []
        for sug in result['improvement_suggestions']:
            if isinstance(sug, dict) and 'issue' in sug and 'suggestion' in sug:
                cleaned_suggestions.append(sug)
            elif isinstance(sug, str):
                cleaned_suggestions.append({"issue": "", "suggestion": sug})
        result['improvement_suggestions'] = cleaned_suggestions
        
        # severity 标准化
        severity = result.get('severity', '')
        valid_severities = ['健康', '轻微', '中等', '严重', '危重']
        if severity not in valid_severities:
            for v in valid_severities:
                if v in severity:
                    result['severity'] = v
                    break
            else:
                symptoms = result.get('symptoms', [])
                diagnosis = result.get('diagnosis', '')
                if (not symptoms or len(symptoms) == 0) and '健康' in diagnosis:
                    result['severity'] = '健康'
                else:
                    result['severity'] = '轻微'
        return cls._ensure_derived_fields(result)

    @classmethod
    def _fallback_response(cls, reason: str) -> dict:
        """失败时的兜底响应"""
        return cls._validate_output({
            "plant_name": "无法确定",
            "plant_name_en": "Unknown",
            "plant_profile": "无法从图片中识别",
            "symptoms": [],
            "severity": "轻微",
            "diagnosis": f"视觉诊断失败：{reason}。请尝试重新上传清晰照片。",
            "causes": [],
            "confidence": 0.0,
            "seasonal_context": "无法判断",
            "growth_stage": "无法确定",
            "observed_features": [],
            "likely_candidates": [],
            "uncertainty_reason": f"诊断失败：{reason}",
            "improvement_suggestions": [
                {"issue": "诊断失败", "suggestion": "请重新上传一张光线充足、叶片清晰的近景照片"}
            ]
        })

    @classmethod
    def _parse_from_text(cls, text: str) -> dict:
        """从非结构化文本中尽量提取关键信息"""
        import re
        result = {}
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if '植物名' in line or '名称' in line:
                result['plant_name'] = line.split('：', 1)[-1].split(':', 1)[-1].strip()
            elif '严重' in line:
                for s in ['健康', '轻微', '中等', '严重', '危重']:
                    if s in line:
                        result['severity'] = s
                        break
            elif '置信度' in line or 'confidence' in line.lower():
                try:
                    match = re.search(r'([0-9.]+)', line)
                    if match:
                        result['confidence'] = float(match.group(1))
                except Exception:
                    pass
            elif '不确定' in line or '无法' in line:
                if '原因' in line:
                    result['uncertainty_reason'] = line.split('：', 1)[-1].split(':', 1)[-1].strip()
        
        # 尝试从文本中提取 observed_features
        if 'observed_features' not in result:
            features = []
            in_features = False
            for line in lines:
                if '特征' in line or '观察' in line:
                    in_features = True
                elif in_features and (line.startswith('-') or line.startswith('•') or re.match(r'^\d+[.、]', line)):
                    feat = re.sub(r'^[-•\d.、\s]+', '', line).strip()
                    if feat and len(feat) > 3:
                        features.append(feat)
                elif in_features and line == '':
                    break
            if features:
                result['observed_features'] = features[:5]
        
        return result
