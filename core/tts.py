"""
MiniMax TTS 工具模块
支持 text-to-speech 和流式 TTS
"""

import io
import os
import tempfile
from pathlib import Path

from openai import OpenAI

from core.config import load_config, DATA_DIR

# 默认音色
DEFAULT_VOICE = "Bowen_Mandarin"

# 可用音色表（中文）
VOICES = {
    "Bowen_Mandarin": "男声，温和稳重（默认）",
    "Tianyu_Mandarin": "男声，新闻播报风格",
    "Xiaoyi_Mandarin": "女声，温柔自然",
    "Cove": "女声，活泼清晰",
    "Shanshan_Mandarin": "女声，正式温和",
}


def get_tts_client() -> OpenAI:
    """获取配置好的 MiniMax TTS 客户端"""
    cfg = load_config()
    return OpenAI(
        api_key=cfg.get("api_key", ""),
        base_url=cfg.get("base_url", "https://api.minimaxi.com/v1"),
    )


def text_to_speech(
    text: str,
    voice: str = DEFAULT_VOICE,
    model: str = "minimax/speech-02-hd",
    output_path: str = None,
) -> str:
    """
    将文字转换为语音文件（.mp3）

    Args:
        text: 要合成的文字内容
        voice: 音色名称，默认 Bowen_Mandarin
        model: 模型，默认 minimax/speech-02-hd（高质量）
        output_path: 输出文件路径，为 None 则自动生成

    Returns:
        输出文件路径
    """
    if not text or not text.strip():
        return ""

    client = get_tts_client()

    if output_path is None:
        tmp_dir = DATA_DIR / "tts_audio"
        tmp_dir.mkdir(exist_ok=True)
        import hashlib
        fname = hashlib.md5((text + voice).encode()).hexdigest()[:12]
        output_path = str(tmp_dir / f"{fname}.mp3")

    try:
        response = client.audio.speech.create(
            model=model,
            input=text,
            voice=voice,
        )
        response.stream_to_file(output_path)
        print(f"[TTS] 已合成音频: {output_path}")
        return output_path
    except Exception as e:
        print(f"[TTS] 合成失败: {e}")
        return ""


def stream_tts(
    text: str,
    voice: str = DEFAULT_VOICE,
    model: str = "minimax/speech-02-turbo",
) -> bytes:
    """
    流式接收 TTS 音频（用于实时播放）

    Args:
        text: 要合成的文字
        voice: 音色
        model: 模型，默认 turbo（低延迟）

    Returns:
        完整的音频字节数据
    """
    if not text or not text.strip():
        return b""

    client = get_tts_client()
    audio_buffer = io.BytesIO()

    try:
        with client.audio.speech.with_streaming_response.create(
            model=model,
            input=text,
            voice=voice,
            response_format="mp3",
        ) as response:
            for chunk in response.iter_bytes(chunk_size=4096):
                audio_buffer.write(chunk)
        return audio_buffer.getvalue()
    except Exception as e:
        print(f"[TTS] 流式合成失败: {e}")
        return b""


def tts_available() -> bool:
    """检查 TTS 是否可用（API Key 是否配置）"""
    try:
        cfg = load_config()
        return bool(cfg.get("api_key"))
    except Exception:
        return False


def get_user_voice(user_id: str, platform: str = "lark") -> str:
    """获取用户偏好的音色（从用户偏好文件读取）"""
    prefs_file = DATA_DIR / "tts_preferences.json"
    if prefs_file.exists():
        try:
            import json
            prefs = json.loads(prefs_file.read_text(encoding="utf-8"))
            key = f"{platform}:{user_id}"
            return prefs.get(key, {}).get("voice", DEFAULT_VOICE)
        except Exception:
            pass
    return DEFAULT_VOICE


def is_tts_enabled_for_user(user_id: str, platform: str = "lark") -> bool:
    """检查用户是否开启了 TTS"""
    cfg = load_config()
    # 全局默认开关
    default_enabled = cfg.get("tts_auto", False)

    prefs_file = DATA_DIR / "tts_preferences.json"
    if prefs_file.exists():
        try:
            import json
            prefs = json.loads(prefs_file.read_text(encoding="utf-8"))
            key = f"{platform}:{user_id}"
            # 用户有个人设置，以用户设置为准
            if key in prefs:
                return prefs[key].get("enabled", default_enabled)
        except Exception:
            pass

    return default_enabled


def set_user_ttsPreference(
    user_id: str,
    platform: str,
    enabled: bool,
    voice: str = None,
):
    """设置用户 TTS 偏好"""
    prefs_file = DATA_DIR / "tts_preferences.json"
    try:
        import json
        if prefs_file.exists():
            prefs = json.loads(prefs_file.read_text(encoding="utf-8"))
        else:
            prefs = {}
    except Exception:
        prefs = {}

    key = f"{platform}:{user_id}"
    if key not in prefs:
        prefs[key] = {"enabled": False, "voice": DEFAULT_VOICE}

    prefs[key]["enabled"] = enabled
    if voice:
        prefs[key]["voice"] = voice

    prefs_file.parent.mkdir(exist_ok=True, parents=True)
    prefs_file.write_text(json.dumps(prefs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[TTS] 用户 {key} TTS偏好已更新: enabled={enabled}, voice={voice or DEFAULT_VOICE}")
