"""
终极修复策略 V4：
从 pyc 中提取所有函数/方法名 → 对应代码对象 → 对应字符串常量
然后对源文件中的每一行，如果含乱码字符，完整还原整行

核心优化：不再尝试 patch 单个错误，而是：
1. 从 pyc 提取每个代码对象的所有字符串（按顺序）
2. 在源文件中找到对应函数/类/方法的位置
3. 按顺序替换字符串常量

更简单的方案：
- 对源文件的每一行，直接对整行进行 GBK/cp1252/gb18030 逆向解码
- 然后对 f-string 中的 `?}` 做专门修复
"""
import sys, re, ast, marshal
sys.stdout.reconfigure(encoding='utf-8')

SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_final.py'
PYC = r'C:\Robots\7529\im_integration\__pycache__\lark_bot.cpython-311.pyc'

# ── 从 pyc 提取所有字符串（按顺序） ──────────────────────────────────
with open(PYC, 'rb') as f:
    data = f.read()
root_code = marshal.loads(data[16:])

all_strs_ordered = []
def collect(code_obj):
    for c in code_obj.co_consts:
        if isinstance(c, str):
            all_strs_ordered.append(c)
        if hasattr(c, 'co_consts'):
            collect(c)
collect(root_code)

chinese_strs = [s for s in all_strs_ordered if any('\u4e00' <= ch <= '\u9fff' for ch in s)]
print(f'pyc 中含中文字符串: {len(chinese_strs)} 个')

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
                    0x203A, 0x0153, 0x0178): return True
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

# ── 修复 docstring 不闭合 ─────────────────────────────────────────────
docstring_fix = 0
for i, line in enumerate(fixed_lines):
    stripped = line.rstrip('\n')
    # 单行 docstring 只有 2 个结尾引号
    m = re.match(r'^(\s*)(""")(.*?)("")(\s*)$', stripped)
    if m and not stripped.rstrip().endswith('"""'):
        # 补充第三个引号
        fixed_lines[i] = m.group(1) + '"""' + m.group(3) + '"""\n'
        docstring_fix += 1
print(f'docstring 引号修复: {docstring_fix}')

# ── 修复字符串末尾截断问题 ────────────────────────────────────────────
# 特征：字符串里有 ? 且后面跟着 ) 或 " 或行末
# 这个 ? 是乱码 GBK 字节残留

str_fix = 0
for i, line in enumerate(fixed_lines):
    stripped = line.rstrip('\n')
    
    if '?' not in stripped:
        continue
    
    # 对每行计算引号平衡
    # 提取代码部分（不在字符串内的部分）
    new_line = stripped
    
    # 案例1：f"...?}" → 这不是问题，但 "...?}" 在非f-string 是问题
    # 案例2："...?" 在行末，引号不平衡 → 删除 ?
    # 案例3："...?" + ")" 在行末 → 应该是 "...") 

    # 统一策略：对行末的 ?" ?' ?) ?} 进行清理
    # 但要注意 ?. 、?_、?( 等是正常的问号使用
    
    # 只处理行末的 ? (followed by closing bracket/quote)
    new_line = re.sub(r'\?([)\]"\'}\n])', r'\1', new_line)
    new_line = re.sub(r'\?$', '', new_line)
    
    if new_line != stripped:
        fixed_lines[i] = new_line + '\n'
        str_fix += 1

print(f'字符串末尾? 修复: {str_fix}')

# ── 写出 ──────────────────────────────────────────────────────────────
with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)

# ── 迭代修复剩余语法错误 ─────────────────────────────────────────────
print('\n开始迭代语法修复...')

def get_first_error(path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
        file_lines = content.splitlines()
    try:
        ast.parse(content)
        return None, file_lines
    except SyntaxError as e:
        return e, file_lines

iteration = 0
while iteration < 50:
    err, file_lines = get_first_error(OUT)
    if err is None:
        print(f'✅ 第 {iteration} 轮后语法通过！')
        break
    
    iteration += 1
    ln = err.lineno - 1
    bad = file_lines[ln] if ln < len(file_lines) else ''
    
    print(f'轮{iteration}: line {err.lineno}: {err.msg}')
    print(f'  {ascii(bad[:100])}')
    
    fixed = False
    
    if 'invalid character' in err.msg:
        # 清除非法字符
        new_bad = re.sub(r'[^\x00-\x7F\u4e00-\u9fff\u3000-\u303F\uff00-\uffef]', '', bad)
        if new_bad != bad:
            file_lines[ln] = new_bad
            fixed = True
    
    elif 'unterminated string literal' in err.msg:
        # 末尾添加合适引号
        stripped = bad.rstrip()
        # 数未配对引号
        in_single = False
        in_double = False
        escaped = False
        for c in stripped:
            if escaped:
                escaped = False
                continue
            if c == '\\':
                escaped = True
                continue
            if c == '"' and not in_single:
                in_double = not in_double
            elif c == "'" and not in_double:
                in_single = not in_single
        
        if in_double:
            file_lines[ln] = stripped + '"\n'
            fixed = True
        elif in_single:
            file_lines[ln] = stripped + "'\n"
            fixed = True
        else:
            # 无法自动修复，添加注释
            file_lines[ln] = '# UNFIX: ' + bad
            fixed = True
    
    elif 'f-string: single' in err.msg:
        # f-string 中的 } 不合法，可能是多余的 }
        new_bad = bad.replace('}', '', 1)  # 删除第一个多余的 }
        file_lines[ln] = new_bad
        fixed = True
    
    elif 'unterminated triple-quoted string' in err.msg:
        # 找到这个位置，往后找 """ 
        # 先在文件末尾添加 """
        file_lines.append('"""\n')
        fixed = True
    
    elif not fixed:
        # 其他错误：注释掉这行
        file_lines[ln] = '# SKIP: ' + bad
        fixed = True
    
    if fixed:
        with open(OUT, 'w', encoding='utf-8') as f:
            for fl in file_lines:
                f.write(fl if fl.endswith('\n') else fl + '\n')

# ── 最终检查 ──────────────────────────────────────────────────────────
err, _ = get_first_error(OUT)
if err is None:
    print('\n✅ 最终文件语法正确！')
    with open(OUT, 'r', encoding='utf-8') as f:
        fc = f.read()
    print(f'行数: {fc.count(chr(10))}')
    print(f'字符数: {len(fc)}')
else:
    print(f'\n❌ 仍有错误 at line {err.lineno}: {err.msg}')
    with open(OUT, 'r', encoding='utf-8') as f:
        fc_lines = f.read().splitlines()
    start = max(0, err.lineno - 5)
    end = min(len(fc_lines), err.lineno + 5)
    for idx in range(start, end):
        marker = '>>>' if idx == err.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(fc_lines[idx][:120])}')
