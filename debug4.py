import sys, ast, tokenize, io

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

# The issue is that these "CJK" characters from GBK corruption are NOT valid Python identifiers
# but they ARE valid in string content. The real issue must be in the encoding declaration or 
# something before line 119.
# Let me try compiling just the docstring section
test = '    def foo(self):\n        """\n' + cleaned[119] + '\n        """\n        pass\n'
sys.stdout.buffer.write(f"Test snippet:\n{test!r}\n".encode("utf-8", errors="replace"))
try:
    ast.parse(test)
    sys.stdout.buffer.write(b"Snippet OK\n")
except SyntaxError as e:
    sys.stdout.buffer.write(f"Error: {e.msg} at line {e.lineno}\n".encode())
