import sys, ast, re

src = r"C:\Robots\7529\im_integration\lark_bot.py"
dst = r"C:\Robots\7529\im_integration\lark_bot_fixed.py"

with open(src, "rb") as f:
    raw = f.read()

raw = raw.replace(b"\r\n", b"\n")
content = raw.decode("utf-8", errors="replace")

BLOCK = set()
for cp in range(0xE000, 0xF900): BLOCK.add(cp)
for cp in range(0xD800, 0xE000): BLOCK.add(cp)
BLOCK.add(0xFFFD); BLOCK.add(0x20AC); BLOCK.add(0x00AD)

lines = content.split("\n")

# Strategy: detect lines where trailing content (after last """) adds extra quotes
# causing triple-quote balance issues
# Fix: replace entire corrupted docstring lines

# Replace module-level docstring lines 1-3
lines[0] = '"""'
lines[1] = 'Feishu(Lark) Bot - long connection mode with interactive card support'
lines[2] = '"""'

# Replace all inline """...""" docstrings that got an extra quote at the end
# Pattern: """something"""" (4 quotes at end or mismatched)
manual_fixes = {
    111: '        """JSON request headers"""',
    327: '            print("[Lark] AppID or AppSecret not configured")',
    476: '            await self._send_text(receive_id, receive_id_type, "✅ New conversation created")',
    484: '        if text in ["/compress", "/compress"]:',
    1314: '                "\U0001f4a1 AI compression task started in background\n"',
}
for idx, val in manual_fixes.items():
    if idx < len(lines):
        lines[idx] = val

# Clean all lines
cleaned = ["".join(c for c in line if ord(c) not in BLOCK) for line in lines]

# Fix remaining triple-quote issues: find lines ending with """" (4 quotes)
for i, line in enumerate(cleaned):
    if line.rstrip().endswith('""""'):
        cleaned[i] = line.rstrip()[:-1] + ("\n" if line.endswith("\n") else "")
    elif line.rstrip().endswith('"""""'):
        cleaned[i] = line.rstrip()[:-2] + ("\n" if line.endswith("\n") else "")

content_fixed = "\n".join(cleaned)

# Auto-fix remaining unterminated strings
MAX_ITER = 50
for iteration in range(MAX_ITER):
    try:
        ast.parse(content_fixed)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(content_fixed)
        sys.stdout.buffer.write(f"Success after {iteration} auto-fixes!\n".encode())
        break
    except SyntaxError as e:
        if e.lineno is None:
            sys.stdout.buffer.write(f"SyntaxError (no lineno): {e.msg}\n".encode())
            break
        
        ls = content_fixed.split("\n")
        idx = e.lineno - 1
        bad = ls[idx] if idx < len(ls) else ""
        
        if iteration < 5:
            sys.stdout.buffer.write(f"  Fix {iteration}: line {e.lineno} ({e.msg}): {repr(bad[:80])}\n".encode("utf-8", errors="replace"))
        
        if "unterminated" in e.msg:
            # Add closing quote
            stripped = bad.rstrip()
            ls[idx] = stripped + '"'
        elif "invalid" in e.msg.lower() and e.offset:
            col = e.offset - 1
            if col < len(bad):
                ls[idx] = bad[:col] + bad[col+1:]
        else:
            sys.stdout.buffer.write(f"Unknown: {e.msg} - stopping\n".encode())
            for i in range(max(0,idx-2), min(len(ls), idx+3)):
                sys.stdout.buffer.write(f"  {i+1}: {repr(ls[i][:80])}\n".encode("utf-8", errors="replace"))
            break
        
        content_fixed = "\n".join(ls)
else:
    sys.stdout.buffer.write(b"Max iterations reached, saving partial result\n")
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(content_fixed)
