"""
TTS Agent - 语音合成Agent
职责：根据情绪和文案合成语音
Agent C 实现版本：字节TTS (P0) + Edge-TTS 保底 (P1)
"""

import os
import uuid
import logging
import asyncio
import subprocess
from typing import Tuple

import requests
from config import Config

logger = logging.getLogger(__name__)


class TTSAgent:
    """语音合成Agent"""

    @classmethod
    def synthesize(cls, text: str, mood: str) -> str:
        """
        同步合成语音

        Args:
            text: 要合成的文本（植物自白）
            mood: 情绪标签（决定音色）

        Returns:
            音频文件 URL（如 /static/audio/xxx.mp3）
        """
        filepath, audio_url = cls._generate_audio_path()

        # 优先使用字节 TTS
        if not Config.USE_EDGE_TTS and Config.TTS_API_KEY:
            success = cls._synthesize_bytedance(text, mood, filepath)
            if success:
                logger.info(f"[TTS] 字节TTS合成成功: {audio_url}")
                return audio_url
            logger.warning("[TTS] 字节TTS失败，降级到 Edge-TTS")

        # 保底方案：Edge-TTS
        success = cls._synthesize_edge(text, mood, filepath)
        if success:
            logger.info(f"[TTS] Edge-TTS合成成功: {audio_url}")
            return audio_url

        # 完全失败，返回空
        logger.error("[TTS] 所有TTS方案均失败")
        return ""

    @classmethod
    def synthesize_async(cls, text: str, mood: str) -> str:
        """
        异步合成语音（使用后台线程）

        Returns:
            audio_url（音频文件路径，合成在后台进行）
        """
        import threading
        filepath, audio_url = cls._generate_audio_path()

        def _do_synthesize():
            if not Config.USE_EDGE_TTS and Config.TTS_API_KEY:
                success = cls._synthesize_bytedance(text, mood, filepath)
                if success:
                    return
            cls._synthesize_edge(text, mood, filepath)

        thread = threading.Thread(target=_do_synthesize, daemon=True)
        thread.start()
        logger.info(f"[TTS] 已启动异步合成线程")
        return audio_url

    @classmethod
    def _synthesize_bytedance(cls, text: str, mood: str, filepath: str) -> bool:
        """
        调用字节 TTS API
        参考字节 OpenSpeech API 文档
        """
        try:
            voice_id = cls._get_voice_id(mood)
            url = Config.TTS_BASE_URL
            headers = {
                "Authorization": f"Bearer {Config.TTS_API_KEY}",
                "Content-Type": "application/json",
            }
            payload = {
                "appid": "plantwhisper",
                "text": text,
                "voice_id": voice_id,
                "encoding": "mp3",
                "speed_ratio": 1.0,
                "volume_ratio": 1.0,
                "pitch_ratio": 1.0,
            }

            # 情绪微调
            if mood == '焦虑':
                payload["speed_ratio"] = 1.15
                payload["pitch_ratio"] = 1.05
            elif mood == '撒娇':
                payload["speed_ratio"] = 1.05
                payload["pitch_ratio"] = 1.1
            elif mood == '坦诚':
                payload["speed_ratio"] = 0.9
                payload["volume_ratio"] = 0.9

            resp = requests.post(url, headers=headers, json=payload, timeout=15)
            resp.raise_for_status()
            data = resp.json()

            # 字节 TTS 返回 base64 编码音频或 URL
            if "data" in data and isinstance(data["data"], str):
                audio_data = data["data"]
                # 尝试 base64 解码
                import base64
                try:
                    decoded = base64.b64decode(audio_data)
                    with open(filepath, 'wb') as f:
                        f.write(decoded)
                    return True
                except Exception:
                    pass
            # 也可能是二进制直接返回
            if resp.headers.get('Content-Type', '').startswith('audio/'):
                with open(filepath, 'wb') as f:
                    f.write(resp.content)
                return True

            logger.warning(f"[TTS-ByteDance] 响应格式异常: {data.keys() if isinstance(data, dict) else 'unknown'}")
            return False

        except Exception as e:
            logger.warning(f"[TTS-ByteDance] 请求失败: {e}")
            return False

    @classmethod
    def _synthesize_edge(cls, text: str, mood: str, filepath: str) -> bool:
        """
        调用 Edge-TTS（免费保底方案）
        使用 edge-tts 库或子进程调用
        """
        try:
            voice = cls._get_voice_id(mood)

            # 尝试使用 edge-tts Python 库
            try:
                import edge_tts
                communicate = edge_tts.Communicate(text, voice)
                asyncio.run(communicate.save(filepath))
                return True
            except ImportError:
                logger.debug("[TTS-Edge] edge_tts 库未安装，尝试子进程")
            except Exception as e:
                logger.debug(f"[TTS-Edge] edge_tts 库调用失败: {e}")

            # 兜底：使用命令行 edge-tts
            try:
                cmd = [
                    "edge-tts",
                    "--voice", voice,
                    "--text", text,
                    "--write-media", filepath,
                ]
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                if result.returncode == 0 and os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                    return True
                logger.debug(f"[TTS-Edge] 命令行失败: {result.stderr}")
            except FileNotFoundError:
                logger.debug("[TTS-Edge] edge-tts 命令未找到")
            except Exception as e:
                logger.debug(f"[TTS-Edge] 子进程异常: {e}")

            return False

        except Exception as e:
            logger.warning(f"[TTS-Edge] 合成失败: {e}")
            return False

    @classmethod
    def _get_voice_id(cls, mood: str) -> str:
        """根据情绪选择音色"""
        if Config.USE_EDGE_TTS:
            return Config.EDGE_TTS_VOICE_MAP.get(mood, Config.EDGE_TTS_VOICE_MAP['default'])
        # 字节TTS音色映射
        voice_map = {
            '开心': 'zh_female_wanwanxiaohe_moon_bigtts',
            '撒娇': 'zh_female_wanwanxiaohe_moon_bigtts',
            '委屈': 'zh_female_qingxinxuesheng_moon_bigtts',
            '焦虑': 'zh_male_jingqiangkanye_moon_bigtts',
            '坦诚': 'zh_female_sajiaonvyou_moon_bigtts',
        }
        return voice_map.get(mood, Config.TTS_VOICE_ID)

    @classmethod
    def _generate_audio_path(cls) -> Tuple[str, str]:
        """生成音频文件路径和 URL"""
        filename = f"{uuid.uuid4().hex}.mp3"
        filepath = os.path.join(Config.AUDIO_FOLDER, filename)
        audio_url = f"/static/audio/{filename}"
        return filepath, audio_url
