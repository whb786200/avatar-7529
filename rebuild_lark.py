import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py.bak"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

def is_valid_char(c):
    cp = ord(c)
    if cp <= 0x7F: return True
    # CJK Unified Ideographs
    if 0x4E00 <= cp <= 0x9FFF: return True
    # CJK Extension A
    if 0x3400 <= cp <= 0x4DBF: return True
    # CJK Compatibility
    if 0xF900 <= cp <= 0xFAFF: return True
    # CJK punctuation, fullwidth
    if 0x3000 <= cp <= 0x303F: return True
    if 0xFF00 <= cp <= 0xFFEF: return True
    # General punctuation
    if 0x2000 <= cp <= 0x206F: return True
    # Arrows, math
    if 0x2190 <= cp <= 0x21FF: return True
    # Emoji
    if 0x1F300 <= cp <= 0x1FFFF: return True
    # Latin extended
    if 0x0080 <= cp <= 0x024F: return True
    return False

out_lines = []
for lineno, line in enumerate(lines, start=1):
    # Check if line has any invalid chars
    has_invalid = any(not is_valid_char(c) for c in line if c not in '\r\n')
    
    if has_invalid:
        # Try to clean it
        cleaned = "".join(c if is_valid_char(c) else "" for c in line)
        # Check if it's now syntactically problematic (unterminated string)
        stripped = cleaned.rstrip("\r\n").rstrip()
        # If line is inside a string literal (starts with spaces and a quote char in middle)
        # and cleaning removed the closing quote, fix it
        # Simple check: if stripped ends with a char that is not a quote/comma/paren
        # and the line has an opening quote, add closing quote
        # Better: just replace the whole content of string literals that are broken
        # 
        # Actually, let's just replace any remaining invalid chars with empty string
        out_lines.append(cleaned)
    else:
        out_lines.append(line)

content = "".join(out_lines)

import ast
try:
    ast.parse(content)
    out_path = r"C:\Robots\7529\im_integration\lark_bot.py"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"Saved OK - {len(out_lines)} lines")
except SyntaxError as e:
    print(f"SyntaxError at line {e.lineno}: {e.msg}")
    ls = content.split("\n")
    if e.lineno:
        for i in range(max(0, e.lineno-3), min(len(ls), e.lineno+4)):
            print(f"  {i+1}: {ls[i][:120]!r}")
