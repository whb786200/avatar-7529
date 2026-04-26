"""
从 pyc 字节码提取正确的字符串常量，然后修复损坏的源文件
策略：
1. 从 pyc 提取所有字符串常量（原始正确中文）
2. 读取损坏的源文件
3. 识别乱码行（含私有区字符），找到其对应的正确字符串
4. 用正确字符串替换
"""
import sys, marshal, ast, re, types
sys.stdout.reconfigure(encoding='utf-8')

PYC = r'C:\Robots\7529\im_integration\__pycache__\lark_bot.cpython-311.pyc'
SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_rebuilt.py'

# ── Step 1: 提取 pyc 中所有字符串 ──────────────────────────────────────────
with open(PYC, 'rb') as f:
    data = f.read()

root_code = marshal.loads(data[16:])

all_strings = set()

def collect_strings(code_obj):
    for const in code_obj.co_consts:
        if isinstance(const, str):
            all_strings.add(const)
        elif isinstance(const, (bytes,)):
            pass
        elif hasattr(const, 'co_consts'):
            collect_strings(const)

collect_strings(root_code)
print(f'从 pyc 提取字符串数: {len(all_strings)}')

# 过滤：只保留含中文的字符串（这些才是需要修复的）
chinese_strings = {s for s in all_strings if any('\u4e00' <= c <= '\u9fff' for c in s)}
print(f'含中文字符串数: {len(chinese_strings)}')

# ── Step 2: 读取损坏的源文件 ───────────────────────────────────────────────
with open(SRC, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f'源文件行数: {len(lines)}')

# 找含乱码的行（含私有区字符 U+E000-U+F8FF）
PRIVATE_RE = re.compile(r'[\ue000-\uf8ff\ufffd]')

def has_garbage(line):
    return bool(PRIVATE_RE.search(line))

def extract_string_content(line):
    """从一行中提取字符串内容（去掉引号外的代码部分）"""
    # 匹配字符串字面量
    results = []
    # 简单提取引号内容
    for m in re.finditer(r'"""(.*?)"""', line, re.DOTALL):
        results.append(m.group(1))
    for m in re.finditer(r'"([^"]*)"', line):
        results.append(m.group(1))
    for m in re.finditer(r"'([^']*)'", line):
        results.append(m.group(1))
    return results

# ── Step 3: 建立乱码片段 → 正确字符串的映射 ───────────────────────────────
# 关键思路：乱码字符串仍然保留了原始正确字符串中的ASCII部分
# 我们用 ASCII 骨架来匹配正确字符串

def ascii_skeleton(s):
    """提取字符串中的ASCII字符作为骨架"""
    return ''.join(c for c in s if ord(c) < 128)

# 建立正确字符串的 ASCII 骨架索引
skeleton_to_correct = {}
for s in chinese_strings:
    skel = ascii_skeleton(s)
    if skel and len(skel) > 3:
        if skel not in skeleton_to_correct:
            skeleton_to_correct[skel] = []
        skeleton_to_correct[skel].append(s)

print(f'骨架索引数: {len(skeleton_to_correct)}')

# ── Step 4: 用更聪明的方式修复 ─────────────────────────────────────────────
# 因为乱码模式是：正确UTF-8字节被错误解码，
# 我们尝试反向操作：把乱码字符的bytes解析为不同编码
def try_decode_garbage(garbage_str):
    """尝试把乱码字符串恢复"""
    # 乱码的产生：GBK字节 → UTF-8错误解码
    # 我们把乱码字符重新编码为某种方式，然后按GBK解码
    
    # 方法1：latin-1 round-trip
    try:
        raw = garbage_str.encode('utf-8', errors='surrogatepass')
    except:
        pass
    
    # 方法2：直接用ord提取码点，尝试构建字节序列
    # 私有区字符 U+E000-U+F8FF 通常是GBK字节对的UTF-8误解码
    result = []
    i = 0
    chars = list(garbage_str)
    while i < len(chars):
        c = chars[i]
        code = ord(c)
        if 0xE000 <= code <= 0xF8FF:
            # 这个字符可能是3字节UTF-8误解码后的私有区映射
            # 试着用它的低字节
            result.append(code & 0xFF)
        elif 0x80 <= code <= 0x9F:
            result.append(code)
        elif code < 0x80:
            result.append(code)
        elif 0x4E00 <= code <= 0x9FFF:
            # 可能是正确的中文（UTF-8解码正确）
            try:
                b = c.encode('gbk')
                result.extend(b)
            except:
                try:
                    b = c.encode('utf-8')
                    result.extend(b)
                except:
                    result.append(0x3F)  # ?
        else:
            try:
                b = c.encode('gbk')
                result.extend(b)
            except:
                try:
                    b = c.encode('utf-8')
                    result.extend(b)
                except:
                    result.append(0x3F)
        i += 1
    
    try:
        return bytes(result).decode('gbk', errors='replace')
    except:
        return None

# ── Step 5: 主要修复逻辑 ───────────────────────────────────────────────────
# 由于乱码非常严重，直接重建文件的注释和docstring
# 策略：对含乱码的注释行 → 删除中文内容，只保留ASCII骨架
# 对含乱码的字符串 → 尝试从 pyc 中匹配

fixed_lines = []
fix_count = 0
skip_count = 0

for i, line in enumerate(lines, 1):
    if not has_garbage(line):
        fixed_lines.append(line)
        continue
    
    stripped = line.rstrip('\n\r')
    indent = len(stripped) - len(stripped.lstrip())
    indent_str = stripped[:indent]
    content = stripped.lstrip()
    
    # 情况1：纯注释行（# 开头）
    if content.startswith('#'):
        # 提取 # 后的ASCII内容
        comment = content[1:].strip()
        ascii_part = ascii_skeleton(comment)
        if ascii_part.strip():
            fixed_lines.append(f'{indent_str}# {ascii_part}\n')
        else:
            # 完全乱码，用 pyc 中匹配
            fixed_lines.append(f'{indent_str}# (注释内容已损坏)\n')
        fix_count += 1
        continue
    
    # 情况2：docstring 行（包含 """）
    if '"""' in content:
        ascii_part = ascii_skeleton(content)
        # 尝试在 pyc 字符串里找对应的
        matched = None
        for skel, candidates in skeleton_to_correct.items():
            if skel and skel in ascii_part and len(skel) > 5:
                # 找最长匹配
                for cand in candidates:
                    if len(cand) > 0:
                        matched = cand
                        break
                if matched:
                    break
        
        if matched:
            # 重建 docstring 行
            quote_count = content.count('"""')
            if quote_count >= 2:
                fixed_lines.append(f'{indent_str}"""{matched}"""\n')
            elif content.startswith('"""'):
                fixed_lines.append(f'{indent_str}"""{matched}\n')
            else:
                fixed_lines.append(f'{indent_str}{matched}"""\n')
            fix_count += 1
        else:
            # 保留ASCII骨架
            ascii_content = re.sub(r'[\ue000-\uf8ff\ufffd\u20ac]', '?', content)
            fixed_lines.append(f'{indent_str}{ascii_content}\n')
            fix_count += 1
        continue
    
    # 情况3：字符串赋值或 raise 语句
    ascii_content = re.sub(r'[\ue000-\uf8ff\ufffd]', '?', content)
    # 欧元符号 \u20ac 通常出现在乱码中
    ascii_content = re.sub(r'\u20ac', '', ascii_content)
    fixed_lines.append(f'{indent_str}{ascii_content}\n')
    fix_count += 1

print(f'\n修复行数: {fix_count}')
print(f'跳过行数: {skip_count}')

# ── Step 6: 写出修复后的文件 ───────────────────────────────────────────────
with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(fixed_lines)

print(f'\n已写入: {OUT}')

# ── Step 7: 检查语法 ────────────────────────────────────────────────────────
import ast
with open(OUT, 'r', encoding='utf-8') as f:
    content = f.read()

errors = []
try:
    ast.parse(content)
    print('语法检查: 通过！')
except SyntaxError as e:
    print(f'语法错误 at line {e.lineno}: {e.msg}')
    src_lines = content.splitlines()
    start = max(0, e.lineno - 3)
    end = min(len(src_lines), e.lineno + 3)
    for idx in range(start, end):
        marker = '>>>' if idx == e.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(src_lines[idx])}')
