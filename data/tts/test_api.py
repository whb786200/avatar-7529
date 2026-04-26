import requests
import base64
import json

API_KEY = "sk-api-ibMO0Gk060KBo22361sfJHzV7ZWq79lptVXOWWoyHOhxzFSu6ZuCHpUgqMdideORrWHKlZqKrev7WZFF8Cdaz2egUKcbgr6Fd-fN5df3S2xPcoZK4FCzxxU"

url = "https://api.minimax.chat/v1/t2a_v2"
headers = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

data = {
    "model": "speech-02-hd",
    "text": "hello",
    "stream": False,
    "voice_setting": {
        "voice_id": "male-qn-qingse",
        "speed": 1.0,
        "volume": 1.0,
        "pitch": 0,
        "emotion": "neutral"
    },
    "audio_setting": {
        "audio_format": "mp3",
        "sample_rate": 32000
    }
}

print("Calling API...")
resp = requests.post(url, headers=headers, json=data, timeout=60)
print(f"Status: {resp.status_code}")

result = resp.json()
audio_b64 = result.get("data", {}).get("audio", "")
print(f"Base64 length: {len(audio_b64)}")

if audio_b64:
    decoded = base64.b64decode(audio_b64)
    with open("check.mp3", "wb") as f:
        f.write(decoded)
    print(f"Decoded size: {len(decoded)}")
    print(f"Header: {decoded[:10].hex()}")
else:
    print("No audio data!")
    print(result)
