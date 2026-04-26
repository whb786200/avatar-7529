#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
飞书语音播报机器人 v5
功能：接收文字 → MiniMax TTS生成语音 → 飞书发送
"""

import os
import sys
import requests
import subprocess
import base64

# ========== 配置区 ==========
API_KEY = "sk-api-ibMO0Gk060KBo22361sfJHzV7ZWq79lptVXOWWoyHOhxzFSu6ZuCHpUgqMdideORrWHKlZqKrev7WZFF8Cdaz2egUKcbgr6Fd-fN5df3S2xPcoZK4FCzxxU"
FFMPEG_PATH = r"C:\Robots\7529\data\tts\ffmpeg\ffmpeg-8.1-essentials_build\bin\ffmpeg.exe"
TTS_DIR = r"C:\Robots\7529\data\tts"
TEMP_MP3 = os.path.join(TTS_DIR, "temp.mp3")
OUTPUT_OPUS = os.path.join(TTS_DIR, "output.opus")

# ========== MiniMax TTS API ==========
def generate_speech(text, voice_id="male-qn-qingse"):
    """调用MiniMax API生成语音"""
    url = "https://api.minimax.chat/v1/t2a_v2"
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    data = {
        "model": "speech-02-hd",
        "text": text,
        "stream": False,
        "voice_setting": {
            "voice_id": voice_id,
            "speed": 1.0,
            "volume": 1.0,
            "pitch": 0,
            "emotion": "neutral"
        },
        "audio_setting": {
            "audio_format": "mp3",
            "sample_rate": 32000,
            "bitrate": 128000
        }
    }
    
    print(f"🎙️ 正在生成语音...")
    
    response = requests.post(url, headers=headers, json=data, timeout=60)
    
    if response.status_code == 200:
        result = response.json()
        
        audio_base64 = result.get("data", {}).get("audio")
        if audio_base64:
            audio_data = base64.b64decode(audio_base64)
            with open(TEMP_MP3, 'wb') as f:
                f.write(audio_data)
            print(f"✅ MP3保存成功")
            return True
        
    print(f"❌ API错误: {response.text}")
    return False

def convert_to_opus():
    """将MP3转换为Opus格式"""
    if not os.path.exists(TEMP_MP3):
        return False
    
    cmd = [
        FFMPEG_PATH,
        "-i", TEMP_MP3,
        "-ac", "1",
        "-ar", "16000",
        "-c:a", "libopus",
        "-b:a", "32k",
        "-y",
        OUTPUT_OPUS
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode == 0 and os.path.exists(OUTPUT_OPUS):
        size = os.path.getsize(OUTPUT_OPUS)
        print(f"✅ Opus转换成功 ({size} bytes)")
        return True
    
    print(f"❌ Opus转换失败")
    return False

def speak_and_save(text):
    """生成语音"""
    if not generate_speech(text):
        return False
    
    if not convert_to_opus():
        return False
    
    return True

# ========== 主函数 ==========
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python lark_voice_bot.py <要播报的文本>")
        sys.exit(1)
    
    text = " ".join(sys.argv[1:])
    
    print("=" * 50)
    print(f"📝 播报: {text}")
    print("=" * 50)
    
    if speak_and_save(text):
        print(f"\n✅ 成功! 文件: {OUTPUT_OPUS}")
    else:
        print("\n❌ 失败")
