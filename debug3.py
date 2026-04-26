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
cleaned = [("".join(c for c in line if ord(c) not in BLOCK)) for line in lines]

# Check EXACTLY what line 120 contains after cleanup - raw bytes
line120 = cleaned[119]
sys.stdout.buffer.write(f"Line 120 repr: {repr(line120)}\n".encode("ascii", errors="replace"))
# Check each char code
for i, c in enumerate(line120):
    cp = ord(c)
    sys.stdout.buffer.write(f"  [{i}] cp={cp:#06x} repr={repr(c)}\n".encode("ascii", errors="replace"))
    if i > 25: 
        sys.stdout.buffer.write(b"  ... (truncated)\n")
        break
