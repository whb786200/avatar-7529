import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    content = f.read()

content = content.lstrip("\ufeff")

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

cleaned = "".join(clean_char(c) for c in content)

import ast, traceback
try:
    ast.parse(cleaned)
    with open(path, "w", encoding="utf-8") as f:
        f.write(cleaned)
    print("OK - saved")
except SyntaxError as e:
    print(f"SyntaxError line {e.lineno}: {e.msg}")
    lines = cleaned.split("\n")
    if e.lineno:
        for i in range(max(0, e.lineno-2), min(len(lines), e.lineno+2)):
            print(f"  {i+1}: {lines[i][:100]!r}")
