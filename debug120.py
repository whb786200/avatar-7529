import sys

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

line120 = lines[119]
line120_cleaned = "".join(c for c in line120 if ord(c) not in BLOCK)

sys.stdout.buffer.write(f"Original line 120: {repr(line120[:80])}\n".encode("utf-8", errors="replace"))
sys.stdout.buffer.write(f"Cleaned line 120: {repr(line120_cleaned[:80])}\n".encode("utf-8", errors="replace"))
sys.stdout.buffer.write(f"Non-ASCII chars:\n".encode())
for i, c in enumerate(line120_cleaned):
    cp = ord(c)
    if cp > 0x7F:
        sys.stdout.buffer.write(f"  pos {i}: U+{cp:04X}\n".encode())
