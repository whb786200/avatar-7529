import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

# Print lines 110-135 to find remaining issues
for i, line in enumerate(lines[110:135], start=111):
    sys.stdout.buffer.write(f"{i}: {repr(line)}\n".encode("utf-8"))
