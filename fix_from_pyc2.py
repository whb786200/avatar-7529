"""
精确修复策略：
1. 从 pyc 提取所有含中文字符串（按出现顺序）
2. 对损坏源文件，定位每个乱码字符串的位置
3. 用 ASCII 骨架精确匹配

关键洞察：
- 乱码字符串仍保留了所有 ASCII 字符不变（如 file_key, chat_id 等）
- 只有中文/GBK字节被错误解码
- 所以可以用 ASCII 骨架在 pyc 字符串中精确找到对应项
"""
import sys, marshal, re, ast
sys.stdout.reconfigure(encoding='utf-8')

PYC = r'C:\Robots\7529\im_integration\__pycache__\lark_bot.cpython-311.pyc'
SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_rebuilt.py'

# ── Step 1: 提取所有字符串（按深度优先顺序）──────────────────────────
with open(PYC, 'rb') as f:
    data = f.read()

root_code = marshal.loads(data[16:])

all_strings = []

def collect(code_obj):
    for const in code_obj.co_consts:
        if isinstance(const, str):
            all_strings.append(const)
        if hasattr(const, 'co_consts'):
            collect(const)

collect(root_code)

# 只关注含中文的字符串
chinese_strings = [s for s in all_strings if any('\u4e00' <= c <= '\u9fff' for c in s)]
print(f'含中文字符串数: {len(chinese_strings)}')

# ── Step 2: 读取损坏文件 ──────────────────────────────────────────────
with open(SRC, 'r', encoding='utf-8') as f:
    source = f.read()

lines = source.splitlines(keepends=True)
PRIVATE_RE = re.compile(r'[\ue000-\uf8ff\ufffd\u20ac\u0101\u0113\u011b\u012b\u014d\u016b\u01ce\u01d0\u01d2\u01d4\u01d6\u01d8\u01da\u01dc]')

def has_garbage(s):
    return bool(PRIVATE_RE.search(s))

def ascii_skeleton(s):
    """提取字符串中的 ASCII 可打印字符"""
    return ''.join(c for c in s if 32 <= ord(c) < 128)

def similarity(a_skel, b):
    """检查 a_skel (ASCII骨架) 是否是 b 字符串的骨架子集"""
    b_skel = ascii_skeleton(b)
    # 要求 a_skel 的80%以上字符出现在 b_skel 中（顺序匹配）
    if not a_skel:
        return 0.0
    match = 0
    j = 0
    for c in a_skel:
        while j < len(b_skel):
            if b_skel[j] == c:
                match += 1
                j += 1
                break
            j += 1
    return match / len(a_skel)

def find_best_match(garbage_str):
    """在 pyc 字符串中找到最佳匹配"""
    skel = ascii_skeleton(garbage_str)
    if len(skel) < 3:
        return None, 0.0
    
    best = None
    best_score = 0.0
    
    for s in chinese_strings:
        score = similarity(skel, s)
        if score > best_score:
            best_score = score
            best = s
    
    return best, best_score

# ── Step 3: 逐行修复 ──────────────────────────────────────────────────
fixed_lines = []
fix_stats = {'comment': 0, 'string': 0, 'fallback': 0, 'ok': 0}

# 用于追踪多行字符串（docstring）
in_multiline = False
multiline_quote = None
multiline_buffer = []
multiline_start_idx = None

i = 0
while i < len(lines):
    line = lines[i]
    
    if not has_garbage(line):
        fixed_lines.append(line)
        fix_stats['ok'] += 1
        i += 1
        continue
    
    stripped = line.rstrip('\n\r')
    indent_str = stripped[:len(stripped) - len(stripped.lstrip())]
    content = stripped.lstrip()
    
    # 情况1：纯注释行
    if content.startswith('#'):
        comment_text = content[1:].strip()
        best, score = find_best_match(comment_text)
        if best and score > 0.6:
            fixed_lines.append(f'{indent_str}# {best}\n')
        else:
            # 清理乱码字符
            clean = PRIVATE_RE.sub('', comment_text)
            clean = re.sub(r'\s+', ' ', clean).strip()
            fixed_lines.append(f'{indent_str}# {clean}\n')
        fix_stats['comment'] += 1
        i += 1
        continue
    
    # 情况2：含 """ 的行（docstring）
    if '"""' in content:
        # 提取引号之间的内容
        # 可能情况：单行 """xxx""" 或 多行开始 """xxx
        
        # 先清理乱码
        clean_content = PRIVATE_RE.sub('', content)
        # 尝试找到字符串内容并匹配
        
        # 找出 """ 之间的文本
        parts = content.split('"""')
        if len(parts) >= 3:
            # 单行 docstring: xxx """content""" xxx
            inner = parts[1]
            best, score = find_best_match(inner)
            if best and score > 0.5:
                result = parts[0] + '"""' + best + '"""' + '"""'.join(parts[2:])
                fixed_lines.append(f'{indent_str}{result}\n')
            else:
                clean = PRIVATE_RE.sub('', content)
                fixed_lines.append(f'{indent_str}{clean}\n')
        else:
            # 可能是多行docstring的一部分
            clean = PRIVATE_RE.sub('', content)
            fixed_lines.append(f'{indent_str}{clean}\n')
        
        fix_stats['string'] += 1
        i += 1
        continue
    
    # 情况3：含字符串字面量的代码行
    # 查找行内字符串 "..." 或 '...'
    def replace_garbage_string(line_str):
        result = []
        pos = 0
        for m in re.finditer(r'(?:"([^"\\]*(?:\\.[^"\\]*)*)")|(?:\'([^\'\\]*(?:\\.[^\'\\]*)*)\')', line_str):
            result.append(line_str[pos:m.start()])
            inner = m.group(1) if m.group(1) is not None else m.group(2)
            quote = '"' if m.group(1) is not None else "'"
            
            if has_garbage(inner):
                best, score = find_best_match(inner)
                if best and score > 0.5:
                    result.append(f'{quote}{best}{quote}')
                else:
                    clean = PRIVATE_RE.sub('', inner)
                    result.append(f'{quote}{clean}{quote}')
            else:
                result.append(m.group(0))
            pos = m.end()
        result.append(line_str[pos:])
        return ''.join(result)
    
    fixed_line = replace_garbage_string(stripped)
    # 若仍有乱码（比如 f-string 外的乱码）
    if has_garbage(fixed_line):
        fixed_line = PRIVATE_RE.sub('', fixed_line)
    fixed_lines.append(f'{fixed_line}\n')
    fix_stats['fallback'] += 1
    i += 1

print(f'修复统计: {fix_stats}')

# ── Step 4: 写出 ──────────────────────────────────────────────────────
with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)
print(f'已写出: {OUT}')

# ── Step 5: 语法检查 ──────────────────────────────────────────────────
with open(OUT, 'r', encoding='utf-8') as f:
    rebuilt = f.read()

errors = []
while True:
    try:
        ast.parse(rebuilt)
        print('语法检查: 通过！')
        break
    except SyntaxError as e:
        print(f'语法错误 at line {e.lineno}: {e.msg}')
        r_lines = rebuilt.splitlines()
        start = max(0, e.lineno - 3)
        end = min(len(r_lines), e.lineno + 3)
        for idx in range(start, end):
            marker = '>>>' if idx == e.lineno - 1 else '   '
            print(f'  {marker} {idx+1}: {ascii(r_lines[idx])}')
        break
