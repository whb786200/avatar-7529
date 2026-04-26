path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "rb") as f:
    raw = f.read()

content = raw.decode("utf-8", errors="replace")
lines = content.split("\n")

# Fix line 75 (index 74): auth headers docstring
lines[74] = '        """认证请求头"""'

# Fix lines 80-87 (index 79-86): upload_audio docstring lines
lines[79] = '        上传音频文件，获取 file_key'
lines[82] = '        Feishu 会将其作为语音消息处理'
lines[84] = '        Args:'
lines[85] = '            audio_path: 音频文件本地路径（.mp3/.m4a/.wav）'
lines[86] = '        Returns:\n            file_key 字符串\n        """'

# We need to rebuild properly - line 87 has merged content, fix it
# Actually let rebuild lines 79-87 properly
lines[79] = '        上传音频文件，获取 file_key'
lines[80] = ''
lines[81] = '        使用 im/v1/media/upload_all 接口，file_type=audio'
lines[82] = '        Feishu 会将其作为语音消息处理'
lines[83] = '        Args:'
lines[84] = '            audio_path: 音频文件本地路径（.mp3/.m4a/.wav）'
lines[85] = '        Returns:'
lines[86] = '            file_key 字符串\n        """'

# Fix line 106 (index 105): RuntimeError message  
for i, line in enumerate(lines):
    if "RuntimeError" in line and "\ue576" in line:
        lines[i] = '            raise RuntimeError(f"上传音频失败: {data}")'
        print(f"Fixed RuntimeError at line {i+1}")

content = "\n".join(lines)
with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("Fix applied successfully")
