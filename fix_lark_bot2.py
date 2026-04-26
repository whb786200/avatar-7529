path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8") as f:
    content = f.read()

# Strip BOM if present
content = content.lstrip("\ufeff")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)

print("BOM removed")

# Re-check syntax
import ast
try:
    ast.parse(content)
    print("Syntax OK")
except SyntaxError as e:
    print(f"SyntaxError at line {e.lineno}: {e.msg}")
    lines = content.split("\n")
    if e.lineno:
        for i in range(max(0, e.lineno-3), min(len(lines), e.lineno+2)):
            print(f"  {i+1}: {repr(lines[i])}")
