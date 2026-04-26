import sys, ast

src = r"C:\Robots\7529\im_integration\lark_bot.py"
dst = r"C:\Robots\7529\im_integration\lark_bot_fixed.py"

with open(src, "rb") as f:
    raw = f.read()

content = raw.decode("utf-8", errors="replace")

BLOCK = set()
# Private Use Area
for cp in range(0xE000, 0xF900): BLOCK.add(cp)
# Surrogates  
for cp in range(0xD800, 0xE000): BLOCK.add(cp)
# Replacement char
BLOCK.add(0xFFFD)
# Euro sign (appears in corrupted GBK as part of multi-byte sequence)
BLOCK.add(0x20AC)
# Other chars known to cause SyntaxError in source code
BLOCK.add(0x00AD)  # soft hyphen

def clean(s):
    return "".join(c for c in s if ord(c) not in BLOCK)

lines = content.split("\n")

# Fix line 1315 entirely
lines[1314] = '                "\U0001f4a1 AI压缩任务已在后台启动，完成后自动更新上下文。\\n"'

lines = [clean(line) for line in lines]

content_fixed = "\n".join(lines)

try:
    ast.parse(content_fixed)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(content_fixed)
    sys.stdout.buffer.write(f"Success! Written to {dst}\n".encode())
except SyntaxError as e:
    sys.stdout.buffer.write(f"SyntaxError line {e.lineno}: {e.msg}\n".encode())
    ls = content_fixed.split("\n")
    if e.lineno:
        for i in range(max(0,e.lineno-3), min(len(ls), e.lineno+4)):
            sys.stdout.buffer.write(f"  {i+1}: {repr(ls[i][:120])}\n".encode("utf-8", errors="replace"))
