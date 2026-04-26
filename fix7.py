path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    lines = f.readlines()

line = lines[1314]
print(f"Hex: {line.encode('unicode_escape')}")
print(f"Last 20 chars hex: {[hex(ord(c)) for c in line[-20:]]}")
