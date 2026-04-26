"""
终极修复脚本：
1. 编码还原
2. 修复所有 docstring 引号问题
3. 修复所有 unterminated string (末尾 " 被 GBK 字节吞掉)
4. 修复多行 docstring 里被截断的 ?") 模式
5. 修复 unexpected indent（因为上一行语法错误导致的级联错误）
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
        if code in (0x20AC, 0x0161, 0x017E, 0x0192, 0x201A, 0x201E,
                    0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160,
                    0x2039, 0x0152, 0x017D, 0x2018, 0x2019, 0x201C,
                    0x201D, 0x2022, 0x2013, 0x2014, 0x02DC, 0x2122,
                    0x0161, 0x203A, 0x0153, 0x017E, 0x0178): return True
        if 0x0100 <= code <= 0x017F: return True
    return False

# ── 读取 & 第一轮：编码还原 ───────────────────────────────────────────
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

# ── 第二轮：修复 docstring 引号问题 ──────────────────────────────────
# 1. 单行 """xxx"" → """xxx"""
# 2. 行末 ?") 或 ?) 模式 → 原来是 X") 但末尾 " 被吞
# 3. 行末 ? 开头的字符串但实际上是乱码字符

docstring_fix = 0
string_fix = 0

for i, line in enumerate(fixed_lines):
    stripped = line.rstrip('\n')
    
    # 修复1：单行 docstring 只有 2 个结尾引号
    m = re.match(r'^(\s*)"""(.+?)""(\s*)$', stripped)
    if m and not stripped.rstrip().endswith('"""'):
        fixed_lines[i] = m.group(1) + '"""' + m.group(2) + '"""\n'
        docstring_fix += 1
        continue
    
    # 修复2：print("xxx?) 类型 - 字符串末尾的 " 被 ? 替换了
    # 模式：包含以 ? 结尾的字符串但后面没有 "
    # 如：print("[Lark] xxx?")  实际上 ? 是乱码，后面丢失了 "
    # 检测：行内有 ?" 或 ?) 但字符串不平衡
    
    # 修复3：?') 或 ?) - 末尾残余问号（乱码字节残留）
    # 常见模式：
    #   "...某个中文?" → "...某个中文"
    #   "...某个中文?) → "...某个中文")
    
    # 只对含 ? 结尾字符串的行做处理
    if '?)' in stripped or '?"' in stripped or stripped.rstrip().endswith('?\'') or stripped.rstrip().endswith('?"'):
        # 统计引号是否平衡
        # 简单处理：? 后面跟 ) 或 " 时，移除 ?
        new_line = stripped
        # 模式：？后面跟 ) 或 " 或 ' - 这个 ? 很可能是乱码残留
        new_line = re.sub(r'\?([\)\"\'])', r'\1', new_line)
        if new_line != stripped:
            fixed_lines[i] = new_line + '\n'
            string_fix += 1
            continue

print(f'docstring 引号修复: {docstring_fix}')
print(f'字符串末尾? 修复: {string_fix}')

# ── 写出中间结果 ──────────────────────────────────────────────────────
with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)

# ── 第三轮：分析剩余语法错误 & 逐个修复 ──────────────────────────────
def get_syntax_errors(path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
        lines = content.splitlines()
    errors = []
    temp_lines = lines[:]
    temp_content = content
    
    for _ in range(100):
        try:
            ast.parse(temp_content)
            break
        except SyntaxError as e:
            errors.append((e.lineno, e.msg, temp_lines[e.lineno-1] if e.lineno <= len(temp_lines) else ''))
            idx = e.lineno - 1
            if idx < len(temp_lines):
                temp_lines[idx] = f'# PLACEHOLDER_{idx}'
                temp_content = '\n'.join(temp_lines) + '\n'
    return errors, lines

errors, current_lines = get_syntax_errors(OUT)
print(f'\n剩余语法错误数: {len(errors)}')

# 对 unterminated string 的修复：查找并修复
modified = False
for err_ln, err_msg, err_text in errors:
    if 'unterminated string' in err_msg:
        idx = err_ln - 1
        line = current_lines[idx] if idx < len(current_lines) else ''
        
        # 检查是哪种引号不平衡
        # 去掉已转义的引号再计数
        no_escape = re.sub(r'\\["\']', '', line)
        # 找出字符串
        
        # 策略：在行末添加合适的闭合引号
        stripped_line = line.rstrip()
        
        # 数单引号和双引号（简化计数，不处理嵌套）
        dq_count = no_escape.count('"')
        sq_count = no_escape.count("'")
        
        if dq_count % 2 == 1:
            # 双引号不平衡，在末尾加 "
            current_lines[idx] = stripped_line + '"\n'
            modified = True
        elif sq_count % 2 == 1:
            # 单引号不平衡，在末尾加 '
            current_lines[idx] = stripped_line + "'\n"
            modified = True

if modified:
    print('修复了 unterminated string 错误')
    with open(OUT, 'w', encoding='utf-8') as f:
        f.writelines(current_lines[i] if current_lines[i].endswith('\n') else current_lines[i] + '\n' 
                     for i in range(len(current_lines)))

# ── 最终语法检查 ──────────────────────────────────────────────────────
with open(OUT, 'r', encoding='utf-8') as f:
    final_content = f.read()

try:
    ast.parse(final_content)
    print('\n✅ 语法检查通过！')
    print(f'文件行数: {final_content.count(chr(10))}')
    print(f'文件大小: {len(final_content)} 字符')
except SyntaxError as e:
    print(f'\n❌ 仍有语法错误 at line {e.lineno}: {e.msg}')
    fl = final_content.splitlines()
    start = max(0, e.lineno - 5)
    end = min(len(fl), e.lineno + 5)
    for idx in range(start, end):
        marker = '>>>' if idx == e.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(fl[idx][:120])}')
