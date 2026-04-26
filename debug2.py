import sys, ast

src = r"C:\Robots\7529\im_integration\lark_bot.py"
with open(src, "rb") as f:
    raw = f.read()

raw = raw.replace(b"\r\n", b"\n")
content = raw.decode("utf-8", errors="replace")

BLOCK = set()
for cp in range(0xE000, 0xF900): BLOCK.add(cp)
for cp in range(0xD800, 0xE000): BLOCK.add(cp)
BLOCK.add(0xFFFD); BLOCK.add(0x20AC); BLOCK.add(0x00AD)

lines = content.split("\n")
lines[1314] = '                "\U0001f4a1 AI压缩任务已在后台启动，完成后自动更新上下文。\\n"'
cleaned = [("".join(c for c in line if ord(c) not in BLOCK)) for line in lines]

# Try compiling just lines 1-130 to find the earliest error
partial = "\n".join(cleaned[:130])
# Need to close any open docstrings
partial += '\n"""\n'
try:
    ast.parse(partial)
    sys.stdout.buffer.write(b"Lines 1-130 OK\n")
except SyntaxError as e:
    sys.stdout.buffer.write(f"Error at line {e.lineno}: {e.msg}\n".encode())
    for i in range(max(0,e.lineno-5), min(130, e.lineno+3)):
        sys.stdout.buffer.write(f"  {i+1}: {repr(cleaned[i][:80])}\n".encode("utf-8", errors="replace"))
