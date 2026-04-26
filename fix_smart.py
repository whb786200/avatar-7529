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

# Pre-process: manually fix known broken lines
manual_fixes = {
    111: '        """JSON 请求头"""',
    327: '            print("[Lark] AppID 或 AppSecret 未配置")',
    476: '            await self._send_text(receive_id, receive_id_type, "✅ 已新建对话")',
    484: '        if text in ["/压缩上下文", "/compress"]:',
    1314: '                "\U0001f4a1 AI压缩任务已在后台启动，完成后自动更新上下文。\\n"',
}
for idx, val in manual_fixes.items():
    if idx < len(lines):
        lines[idx] = val

# Clean all lines of blocked chars
cleaned = ["".join(c for c in line if ord(c) not in BLOCK) for line in lines]

# Now do a pass to fix unterminated single-quoted strings on a line
# Pattern: a line that has an odd number of unescaped " inside a string context
# Heuristic: if a line stripped ends with a non-quote non-paren char after string start
def fix_line_string(line):
    """If line looks like it has an unterminated string, append closing quote"""
    stripped = line.rstrip()
    if not stripped:
        return line
    # Check if line has an opening " that doesnt close
    # Count unescaped double quotes
    in_str = False
    i = 0
    last_open = -1
    while i < len(stripped):
        c = stripped[i]
        if c == "\\" and in_str:
            i += 2
            continue
        if c == '"':
            if in_str:
                in_str = False
            else:
                in_str = True
                last_open = i
        i += 1
    if in_str and last_open >= 0:
        # String is open - close it
        return stripped + '"\n' if line.endswith('\n') else stripped + '"'
    return line

cleaned = [fix_line_string(line) for line in cleaned]

content_fixed = "\n".join(cleaned)

MAX_ITER = 20
for iteration in range(MAX_ITER):
    try:
        ast.parse(content_fixed)
        with open(dst, "w", encoding="utf-8", newline="\n") as f:
            f.write(content_fixed)
        sys.stdout.buffer.write(f"Success after {iteration} iterations!\n".encode())
        break
    except SyntaxError as e:
        if e.lineno is None:
            sys.stdout.buffer.write(f"SyntaxError (no lineno): {e.msg}\n".encode())
            break
        
        ls = content_fixed.split("\n")
        bad_line_idx = e.lineno - 1
        bad_line = ls[bad_line_idx] if bad_line_idx < len(ls) else ""
        
        sys.stdout.buffer.write(f"Iter {iteration}: fix line {e.lineno}: {e.msg}\n".encode())
        sys.stdout.buffer.write(f"  Content: {repr(bad_line[:100])}\n".encode("utf-8", errors="replace"))
        
        # Apply fix: if unterminated string, append closing quote
        if "unterminated" in e.msg:
            ls[bad_line_idx] = fix_line_string(bad_line)
        elif "invalid" in e.msg.lower():
            # Remove the problematic char at the reported column
            col = e.offset - 1 if e.offset else 0
            if col < len(bad_line):
                ls[bad_line_idx] = bad_line[:col] + bad_line[col+1:]
        else:
            sys.stdout.buffer.write(f"Unknown error type, stopping\n".encode())
            for i in range(max(0,e.lineno-3), min(len(ls), e.lineno+4)):
                sys.stdout.buffer.write(f"  {i+1}: {repr(ls[i][:120])}\n".encode("utf-8", errors="replace"))
            break
        
        content_fixed = "\n".join(ls)
else:
    sys.stdout.buffer.write(b"Reached max iterations\n")
    # Write whatever we have
    with open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(content_fixed)
