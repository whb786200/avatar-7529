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
cleaned = ["".join(c for c in line if ord(c) not in BLOCK) for line in lines]

# Find all triple-quote occurrences before line 120
# Track if we are inside a triple-quoted string
in_triple = False
for i, line in enumerate(cleaned[:120]):
    count = line.count('"""')
    if count > 0:
        sys.stdout.buffer.write(f"Line {i+1} ({count} triple-quotes): {repr(line[:80])}\n".encode("utf-8", errors="replace"))
        for _ in range(count):
            in_triple = not in_triple
        sys.stdout.buffer.write(f"  -> in_triple={in_triple}\n".encode())
