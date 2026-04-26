import sys, ast, re

src = r"C:\Robots\7529\im_integration\lark_bot.py"
dst = r"C:\Robots\7529\im_integration\lark_bot_fixed.py"

with open(src, "rb") as f:
    raw = f.read()

raw = raw.replace(b"\r\n", b"\n")
content = raw.decode("utf-8", errors="replace")

BLOCK = set()
for cp in range(0xE000, 0xF900): BLOCK.add(cp)
for cp in range(0xD800, 0xE000): BLOCK.add(cp)
BLOCK.add(0xFFFD); BLOCK.add(0x20AC); BLOCK.add(0x00AD)

lines = content.split("\n")

# Fix all known broken lines
fixes = {
    111: '        """JSON 请求头"""',
    327: '            print("[Lark] AppID 或 AppSecret 未配置")',
    476: '            await self._send_text(receive_id, receive_id_type, "✅ 已新建对话")',
    1314: '                "\U0001f4a1 AI压缩任务已在后台启动，完成后自动更新上下文。\\n"',
}
for idx, val in fixes.items():
    lines[idx] = val

cleaned = ["".join(c for c in line if ord(c) not in BLOCK) for line in lines]

content_fixed = "\n".join(cleaned)

try:
    ast.parse(content_fixed)
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(content_fixed)
    sys.stdout.buffer.write(f"Success!\n".encode())
except SyntaxError as e:
    sys.stdout.buffer.write(f"SyntaxError line {e.lineno}: {e.msg}\n".encode())
    ls = content_fixed.split("\n")
    if e.lineno:
        for i in range(max(0,e.lineno-3), min(len(ls), e.lineno+4)):
            sys.stdout.buffer.write(f"  {i+1}: {repr(ls[i][:120])}\n".encode("utf-8", errors="replace"))
