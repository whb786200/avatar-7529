import sys
path = r"C:\Robots\7529\im_integration\lark_bot.py.bak"
with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()
line = lines[119]
sys.stdout.buffer.write(f"Line 120 chars:\n".encode("utf-8"))
for i, c in enumerate(line):
    cp = ord(c)
    if cp > 0x7F:
        sys.stdout.buffer.write(f"  pos {i}: U+{cp:04X}\n".encode("utf-8"))
