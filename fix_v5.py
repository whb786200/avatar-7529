"""
终极修复 V5：
1. 编码还原（GBK/cp1252/gb18030 → UTF-8）
2. 仅对真正有问题的行做最小化修复
3. 不注释/删除任何合法代码行

核心原则：
- 只修复含乱码字符的行（has_garbage 判断）
- 修复单行 docstring 引号不足
- 修复行末字符串截断（? 结尾）
- 修复 f-string 中多余的 }
- 绝不注释掉正常代码
"""
import sys, re, ast, marshal
sys.stdout.reconfigure(encoding='utf-8')

SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_final.py'
PYC = r'C:\Robots\7529\im_integration\__pycache__\lark_bot.cpython-311.pyc'

# ── 从 pyc 提取字符串（用于辅助验证） ────────────────────────────────
with open(PYC, 'rb') as f:
    data = f.read()
root_code = marshal.loads(data[16:])
all_strs = set()
def collect(code_obj):
    for c in code_obj.co_consts:
        if isinstance(c, str):
            all_strs.add(c)
        if hasattr(c, 'co_consts'):
            collect(c)
collect(root_code)
chinese_strs = {s for s in all_strs if any('\u4e00' <= ch <= '\u9fff' for ch in s)}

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

def restore_text(text):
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
        if 0xE000 <= code <= 0xF8FF: return True
        if code == 0xFFFD: return True
        if code in (0x20AC, 0x0192, 0x201A, 0x201E, 0x2026, 0x2020,
                    0x2021, 0x02C6, 0x2030, 0x0160, 0x2039, 0x0152,
                    0x017D, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022,
                    0x2013, 0x2014, 0x02DC, 0x2122, 0x0161, 0x203A,
                    0x0153, 0x017E, 0x0178): return True
        if 0x0100 <= code <= 0x017F: return True
    return False

# ── 读取 & 编码还原 ───────────────────────────────────────────────────
with open(SRC, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f'读取 {len(lines)} 行')
fixed_lines = []
fix_count = 0

for line in lines:
    if has_garbage(line):
        fixed = restore_text(line.rstrip('\n\r'))
        fixed = fixed.replace('\ufffd', '')
        fixed_lines.append(fixed + '\n')
        fix_count += 1
    else:
        fixed_lines.append(line)

print(f'编码还原修复了 {fix_count} 行')

# ── 修复 docstring 引号不足 ───────────────────────────────────────────
docstring_fix = 0
for i, line in enumerate(fixed_lines):
    stripped = line.rstrip('\n')
    # 单行 docstring："""xxx"" 只有两个结尾引号
    if stripped.count('"""') >= 2:
        continue
    m = re.match(r'^(\s*)"""(.+?)""(\s*)$', stripped)
    if m and not stripped.rstrip().endswith('"""'):
        fixed_lines[i] = m.group(1) + '"""' + m.group(2) + '"""\n'
        docstring_fix += 1
print(f'docstring 引号修复: {docstring_fix}')

# ── 修复行末截断字符串 ────────────────────────────────────────────────
# 检测：行末有未闭合的字符串（引号计数奇数）
# 情况1：末尾是 ?) ?' ?" 等 → 删除 ?
# 情况2：末尾是 ? 后换行 → 字符串截断，添加闭合引号
str_fix = 0
for i, line in enumerate(fixed_lines):
    stripped = line.rstrip('\n')
    if '?' not in stripped:
        continue
    
    # 只处理包含字符串字面量的行
    if '"' not in stripped and "'" not in stripped:
        continue
    
    # 模式1：?"  → "   (多余的问号)
    new = re.sub(r'\?"', '"', stripped)
    new = re.sub(r"\?'", "'", new)
    # 模式2：?) → )
    new = re.sub(r'\?\)', ')', new)
    # 模式3：?} → }
    new = re.sub(r'\?\}', '}', new)
    # 模式4：?, → ,
    new = re.sub(r'\?,', ',', new)
    # 模式5：行末的 ? (后面是换行)
    if new.rstrip().endswith('?'):
        new = new.rstrip()[:-1]
    
    if new != stripped:
        fixed_lines[i] = new + '\n'
        str_fix += 1

print(f'字符串末尾? 修复: {str_fix}')

# ── 修复两行合并的问题（注释后面跟代码） ─────────────────────────────
# 如：# 检查是否需要打断进化模?        from im_integration.evolution import evolution_manager
merge_fix = 0
for i, line in enumerate(fixed_lines):
    stripped = line.rstrip('\n')
    # 检测：# 注释行中含有代码片段（多余的缩进+代码）
    m = re.match(r'^(\s*)(#[^#]+?)(\s{4,})((?:from|import|if|while|for|def|class|return|await|async|try|with|raise)\b.+)$', stripped)
    if m:
        indent, comment, _sep, code = m.groups()
        # 拆成两行
        fixed_lines[i] = f'{indent}{comment}\n{indent}{code}\n'
        merge_fix += 1
        continue
    
    # 另一种合并：两个完整语句在同一行（通过 ? 拼接）
    # 如：# 开启?关闭... if ...:
    m2 = re.match(r'^(\s*)(#\s*\S+?\?)\s+(\s*)((?:if|while|for|def|class|return|await)\b.+)$', stripped)
    if m2:
        indent, comment, _sp, code = m2.groups()
        fixed_lines[i] = f'{indent}{comment}\n{indent}{code}\n'
        merge_fix += 1

print(f'合并行拆分: {merge_fix}')

# ── 写出 ──────────────────────────────────────────────────────────────
with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)
print(f'\n已写出: {OUT}')

# ── 精确修复剩余语法错误（不注释代码） ───────────────────────────────
def get_errors(path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    lines = content.splitlines()
    errors = []
    temp = lines[:]
    tc = content
    for _ in range(200):
        try:
            ast.parse(tc)
            break
        except SyntaxError as e:
            errors.append((e.lineno, e.msg, temp[e.lineno-1] if e.lineno <= len(temp) else ''))
            if e.lineno <= len(temp):
                temp[e.lineno-1] = f'pass  # placeholder'
                tc = '\n'.join(temp)
    return errors, lines

errors, cur_lines = get_errors(OUT)
print(f'剩余语法错误: {len(errors)}')

for ln, msg, text in errors[:30]:
    print(f'  line {ln}: {msg}')
    print(f'    {ascii(text[:100])}')
