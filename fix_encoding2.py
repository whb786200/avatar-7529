import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    content = f.read()

content = content.lstrip("\ufeff")

# Remove private use area chars AND euro sign (U+20AC appears in corrupted text)
# Basically remove any non-printable or unusual unicode that causes SyntaxError
# Keep: ASCII + common CJK (U+4E00-U+9FFF) + common punctuation
def clean_char(c):
    cp = ord(c)
    # Keep standard ASCII
    if cp <= 0x7F:
        return c
    # Keep common CJK unified ideographs
    if 0x4E00 <= cp <= 0x9FFF:
        return c
    # Keep common CJK extension / punctuation ranges
    if 0x3000 <= cp <= 0x303F:
        return c
    if 0xFF00 <= cp <= 0xFFEF:
        return c
    if 0x2000 <= cp <= 0x206F:
        return c
    # Keep emoji that are commonly used in strings
    if 0x1F300 <= cp <= 0x1F9FF:
        return c
    # Keep replacement char as empty
    if cp == 0xFFFD:
        return ""
    # Remove everything else (private use area, corrupted bytes, etc.)
    return ""

content = "".join(clean_char(c) for c in content)

import ast
try:
    ast.parse(content)
    sys.stdout.buffer.write(b"Syntax OK\n")
except SyntaxError as e:
    sys.stdout.buffer.write(f"Still broken at line {e.lineno}: {e.msg}\n".encode("utf-8"))
    lines_list = content.split("\n")
    if e.lineno:
        for idx in range(max(0, e.lineno-3), min(len(lines_list), e.lineno+3)):
            sys.stdout.buffer.write(f"  {idx+1}: {repr(lines_list[idx][:120])}\n".encode("utf-8"))
    import sys as _sys; _sys.exit(1)

with open(path, "w", encoding="utf-8") as f:
    f.write(content)
sys.stdout.buffer.write(b"Saved successfully\n")
