import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

lines = [l.lstrip("\ufeff") for l in lines]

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
    cleaned_lines.append("".join(clean_char(c) for c in line))

content = "".join(cleaned_lines)

# Fix line 1315 specifically - it has an unterminated string
# Find it and fix
content_lines = content.split("\n")
for i, line in enumerate(content_lines[1310:1320], start=1311):
    print(f"{i}: {line!r}")
