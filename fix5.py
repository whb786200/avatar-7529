import re, sys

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
    if cp == 0x20AC: return ""
    if cp == 0xFFFD: return ""
    return ""

cleaned_lines = []
for line in lines:
    cl = "".join(clean_char(c) for c in line)
    cleaned_lines.append(cl)

# Fix line 1315 (index 1314) - unterminated string ending
# The line ends with a Chinese char that got partially cleaned, making string unterminated
# Add closing quote
idx = 1314  # 0-based
if cleaned_lines[idx].rstrip("\n").endswith("完成"):
    cleaned_lines[idx] = cleaned_lines[idx].rstrip("\n") + "\"\n"
    print(f"Fixed line 1315: {cleaned_lines[idx]!r}")

content = "".join(cleaned_lines)

import ast
try:
    ast.parse(content)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("OK - saved successfully")
except SyntaxError as e:
    print(f"SyntaxError at line {e.lineno}: {e.msg}")
    ls = content.split("\n")
    if e.lineno:
        for i in range(max(0, e.lineno-2), min(len(ls), e.lineno+3)):
            print(f"  {i+1}: {ls[i][:120]!r}")
