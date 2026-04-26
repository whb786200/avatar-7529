import requests
import json

API_KEY = "sk-api-ibMO0Gk060KBo22361sfJHzV7ZWq79lptVXOWWoyHOhxzFSu6ZuCHpUgqMdideORrWHKlZqKrev7WZFF8Cdaz2egUKcbgr6Fd-fN5df3S2xPcoZK4FCzxxU"

url = "https://api.minimax.chat/v1/t2a_v2"
headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

data = {
    "model": "speech-02-hd",
    "text": "测试语音播报",
    "stream": False,
    "voice_setting": {
        "voice_id": "male-qn-qingse",
        "speed": 1.0,
        "volume": 1.0,
        "pitch": 0,
        "emotion": "neutral"
    }
}

print("Calling API...")
resp = requests.post(url, headers=headers, json=data, timeout=60)
result = resp.json()

# 打印完整响应
print(json.dumps(result, indent=2, ensure_ascii=False))
