import re, sys

path = r"C:\Robots\7529\im_integration\lark_bot.py"

with open(path, "r", encoding="utf-8", errors="replace") as f:
    content = f.read()

# Remove BOM
content = content.lstrip("\ufeff")

# Remove private use area chars (U+E000 to U+F8FF) - these cause SyntaxError
# Replace with empty string (they appear in string/comment content)
content = re.sub(r"[\ue000-\uf8ff]", "", content)

# Also remove other replacement chars that may cause issues
content = content.replace("\ufffd", "")

# Verify syntax
import ast
try:
    ast.parse(content)
    print("Syntax OK")
except SyntaxError as e:
    print(f"Still broken at line {e.lineno}: {e.msg}")
    lines_list = content.split("\n")
    if e.lineno:
        for idx in range(max(0, e.lineno-3), min(len(lines_list), e.lineno+3)):
            print(f"  {idx+1}: {repr(lines_list[idx][:100])}")
    sys.exit(1)

with open(path, "w", encoding="utf-8") as f:
    f.write(content)
print("Saved successfully")
