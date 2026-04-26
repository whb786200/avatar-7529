import sys, ast, re

src = r"C:\Robots\7529\im_integration\lark_bot.py"
dst = r"C:\Robots\7529\im_integration\lark_bot_fixed.py"

with open(src, "rb") as f:
    raw = f.read()

content = raw.decode("utf-8", errors="replace")

# Remove all chars in Private Use Area (U+E000-U+F8FF) and surrogates
# These are the actual U+E1C0 etc that cause SyntaxError
def clean(s):
    result = []
    for c in s:
        cp = ord(c)
        # Remove private use area
        if 0xE000 <= cp <= 0xF8FF:
            continue
        # Remove surrogates
        if 0xD800 <= cp <= 0xDFFF:
            continue
        # Remove replacement character
        if cp == 0xFFFD:
            continue
        result.append(c)
    return "".join(result)

# Also fix line 1315 - replace entirely
lines = content.split("\n")
for i, line in enumerate(lines):
    if i == 1314:  # line 1315 (0-indexed)
        lines[i] = '                "\U0001f4a1 AI压缩任务已在后台启动，完成后自动更新上下文。\\n"'
    else:
        lines[i] = clean(line)

content_fixed = "\n".join(lines)

try:
    ast.parse(content_fixed)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(content_fixed)
    sys.stdout.buffer.write(f"Written to {dst}\n".encode())
except SyntaxError as e:
    sys.stdout.buffer.write(f"SyntaxError line {e.lineno}: {e.msg}\n".encode())
    ls = content_fixed.split("\n")
    if e.lineno:
        for i in range(max(0,e.lineno-3), min(len(ls), e.lineno+4)):
            sys.stdout.buffer.write(f"  {i+1}: {repr(ls[i][:120])}\n".encode("utf-8", errors="replace"))
