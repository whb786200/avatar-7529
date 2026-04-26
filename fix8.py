path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

def clean_char(c):
    cp = ord(c)
    if cp <= 0x7F: return c
    if 0x4E00 <= cp <= 0x9FFF: return c
    if 0x3000 <= cp <= 0x303F: return c
    if 0xFF00 <= cp <= 0xFFEF: return c
    if 0x2014 <= cp <= 0x2015: return c
    if 0x201C <= cp <= 0x201D: return c
    if 0x2018 <= cp <= 0x2019: return c
    if 0x1F300 <= cp <= 0x1F9FF: return c
    return ""

# Replace the broken line 1315 (index 1314) entirely
lines[1314] = '                "\U0001f4a1 AI 压缩任务已在后台启动，完成后自动更新上下文。\\n"\n'

cleaned_lines = []
for line in lines:
    cl = "".join(clean_char(c) for c in line)
    cleaned_lines.append(cl)

content = "".join(cleaned_lines)

import ast
try:
    ast.parse(content)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("Saved OK")
except SyntaxError as e:
    print(f"SyntaxError at line {e.lineno}: {e.msg}")
    ls = content.split("\n")
    if e.lineno:
        for i in range(max(0, e.lineno-2), min(len(ls), e.lineno+3)):
            print(f"  {i+1}: {ls[i][:120]!r}")
