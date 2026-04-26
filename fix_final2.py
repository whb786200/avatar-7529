"""
最终修复：
1. 应用编码还原（GBK/GB18030/cp1252 → UTF-8）
2. 修复不完整的 docstring（只有 2 个结尾引号的情况）
3. 修复残余乱码字符串（那些 has_garbage 没捕到的行）
"""
import sys, re, ast
sys.stdout.reconfigure(encoding='utf-8')

SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_final.py'

# ── 还原函数 ──────────────────────────────────────────────────────────
def restore_char_to_bytes(c):
    code = ord(c)
    if code < 0x80:
        return bytes([code])
    try:
        b = c.encode('cp1252')
        if b[0] <= 0x9F:
            return b
    except UnicodeEncodeError:
        pass
    if 0xE000 <= code <= 0xF8FF:
        try:
            return c.encode('gb18030')
        except UnicodeEncodeError:
            pass
    try:
        return c.encode('gbk')
    except UnicodeEncodeError:
        pass
    try:
        return c.encode('gb18030')
    except UnicodeEncodeError:
        pass
    return c.encode('utf-8')

def restore_line(text):
    raw_bytes = bytearray()
    for c in text:
        raw_bytes.extend(restore_char_to_bytes(c))
    try:
        return raw_bytes.decode('utf-8')
    except UnicodeDecodeError:
        return raw_bytes.decode('utf-8', errors='replace')

def has_garbage(s):
    for c in s:
        code = ord(c)
        if 0xE000 <= code <= 0xF8FF:
            return True
        if code == 0xFFFD:
            return True
        if code in (0x20AC, 0x0161, 0x017E, 0x0192, 0x201A, 0x201E,
                    0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160,
                    0x2039, 0x0152, 0x017D, 0x2018, 0x2019, 0x201C,
                    0x201D, 0x2022, 0x2013, 0x2014, 0x02DC, 0x2122,
                    0x0161, 0x203A, 0x0153, 0x017E, 0x0178):
            return True
        if 0x0100 <= code <= 0x017F:
            return True
    return False

# ── 读取 & 修复乱码 ───────────────────────────────────────────────────
with open(SRC, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f'读取 {len(lines)} 行')

fixed_lines = []
fix_count = 0

for line in lines:
    if has_garbage(line):
        fixed = restore_line(line.rstrip('\n\r'))
        fixed = fixed.replace('\ufffd', '')
        fixed_lines.append(fixed + '\n')
        fix_count += 1
    else:
        fixed_lines.append(line)

print(f'编码还原修复了 {fix_count} 行')

# ── 修复不完整的 docstring ────────────────────────────────────────────
# 模式：单行 """xxx"" （两个结尾引号，应该是三个）
docstring_fix_count = 0
for i, line in enumerate(fixed_lines):
    stripped = line.rstrip()
    # 检查：以 """ 开头，包含内容，以 "" 结尾（不是 """）
    m = re.match(r'^(\s*)"""(.+?)""(\s*)$', stripped)
    if m:
        indent, content, trailing = m.group(1), m.group(2), m.group(3)
        # 确认不是以 """ 结尾（即确实少一个引号）
        if not stripped.endswith('"""'):
            fixed_lines[i] = f'{indent}"""{content}"""\n'
            docstring_fix_count += 1

print(f'docstring 引号修复了 {docstring_fix_count} 行')

# ── 写出 ──────────────────────────────────────────────────────────────
with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)
print(f'已写出: {OUT}')

# ── 语法检查 ──────────────────────────────────────────────────────────
def check_syntax(path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    try:
        ast.parse(content)
        return None, content
    except SyntaxError as e:
        return e, content

err, content = check_syntax(OUT)
if err is None:
    print('✅ 语法检查通过！')
else:
    print(f'❌ 语法错误 at line {err.lineno}: {err.msg}')
    err_lines = content.splitlines()
    # 打印上下文
    start = max(0, err.lineno - 5)
    end = min(len(err_lines), err.lineno + 5)
    for idx in range(start, end):
        marker = '>>>' if idx == err.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(err_lines[idx])}')
    
    # 尝试自动修复：行内含全角字符的 docstring 行
    # 如果错误是 invalid character，说明某行 docstring 没有 # 前缀但有中文
    if 'invalid character' in err.msg:
        bad_line_idx = err.lineno - 1
        bad_line = err_lines[bad_line_idx]
        # 这一行是 docstring 的内容行，但被 Python 当成代码解析
        # 说明上面的 """ 没有正确闭合
        # 向上查找开始的 """
        print(f'\n  问题行: {ascii(bad_line)[:100]}')
        print('  这行被当成代码解析，应该在 docstring 内部')
        print('  需要手动检查上面的 """ 是否闭合')
