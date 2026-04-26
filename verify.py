import sys, ast

path = r"C:\Robots\7529\im_integration\lark_bot.py"
with open(path, "rb") as f:
    raw = f.read()
sys.stdout.buffer.write(f"File size: {len(raw)} bytes\n".encode())

# Check first 10 bytes
sys.stdout.buffer.write(f"First 20 bytes: {raw[:20].hex()}\n".encode())

# Decode UTF-8
content = raw.decode("utf-8", errors="replace")
sys.stdout.buffer.write(f"Total lines: {content.count(chr(10))}\n".encode())

# Check syntax
try:
    ast.parse(content)
    sys.stdout.buffer.write(b"Syntax: OK\n")
except SyntaxError as e:
    sys.stdout.buffer.write(f"Syntax error at line {e.lineno}: {e.msg}\n".encode())
    ls = content.split("\n")
    if e.lineno:
        for i in range(max(0,e.lineno-2), min(len(ls), e.lineno+3)):
            sys.stdout.buffer.write(f"  {i+1}: {repr(ls[i][:100])}\n".encode("utf-8", errors="replace"))
