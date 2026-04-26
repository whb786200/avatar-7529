import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

sys.stdout.buffer.write(f"Total lines: {len(lines)}\n".encode("utf-8"))

# Print all lines with non-ASCII chars that are corrupted (contain replacement chars)
for i, line in enumerate(lines):
    if "\ufffd" in line or any(0xe000 <= ord(c) <= 0xf8ff for c in line):
        sys.stdout.buffer.write(f"{i+1}: {repr(line[:80])}\n".encode("utf-8"))
