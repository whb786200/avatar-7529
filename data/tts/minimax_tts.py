# -*- coding: utf-8 -*-
"""
MiniMax TTS 语音生成
用法: python minimax_tts.py "要说的文字"
"""
import sys
import os
import requests
import json

API_KEY = "sk-api-ibMO0Gk060KBo22361sfJHzV7ZWq79lptVXOWWoyHOhxzFSu6ZuCHpUgqMdideORrWHKlZqKrev7WZFF8Cdaz2egUKcbgr6Fd-fN5df3S2xPcoZK4FCzxxU"

def tts(text, output_path="output.wav"):
    """调用MiniMax TTS生成语音"""
    url = "https://api.minimaxi.com/v1/t2a_v2"
    
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "speech-02-hd",
        "text": text,
        "stream": False,
        "voice_setting": {
            "voice_id": "male-qn-qingse",
            "speed": 1.0,
            "volume": 1.0,
            "pitch": 0
        },
        "output_format": "wav"
    }
    
    print(f"🎙️ 生成语音: {text}")
    
    response = requests.post(url, headers=headers, json=payload, timeout=60)
    
    if response.status_code == 200:
        with open(output_path, 'wb') as f:
            f.write(response.content)
        print(f"✅ 已保存: {output_path}")
        return output_path
    else:
        print(f"❌ 失败: {response.status_code}")
        print(response.text)
        return None

if __name__ == "__main__":
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
        tts(text)
    else:
        # 测试
        tts("你好，我是7529，很高兴为你服务！")
