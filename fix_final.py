"""
lark_bot.py 最终修复脚本
乱码还原公式：每个字符 → (cp1252/gbk/gb18030) bytes → decode utf-8
"""
import sys, re, ast
sys.stdout.reconfigure(encoding='utf-8')

SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_final.py'

def restore_char_to_bytes(c):
    code = ord(c)
    if code < 0x80:
        return bytes([code])
    # cp1252 的 0x80-0x9F 范围（€ š ž 等）
    try:
        b = c.encode('cp1252')
        if b[0] <= 0x9F:
            return b
    except UnicodeEncodeError:
        pass
    # 私有区字符用 GB18030（GBK 私有区扩展）
    if 0xE000 <= code <= 0xF8FF:
        try:
            return c.encode('gb18030')
        except UnicodeEncodeError:
            pass
    # 普通 CJK 用 GBK
    try:
        return c.encode('gbk')
    except UnicodeEncodeError:
        pass
    # 兜底 GB18030
    try:
        return c.encode('gb18030')
    except UnicodeEncodeError:
        pass
    # 保留 UTF-8（正常字符）
    return c.encode('utf-8')

def restore_line(text):
    """还原一整行"""
    raw_bytes = bytearray()
    for c in text:
        raw_bytes.extend(restore_char_to_bytes(c))
    try:
        return raw_bytes.decode('utf-8')
    except UnicodeDecodeError:
        return raw_bytes.decode('utf-8', errors='replace')

def has_garbage(s):
    """判断是否含有乱码字符"""
    for c in s:
        code = ord(c)
        if 0xE000 <= code <= 0xF8FF:  # 私有区
            return True
        if code == 0xFFFD:  # 替换字符
            return True
        # 检测 cp1252 特殊字符（如 € U+20AC, š U+0161 等在代码中不正常出现）
        if code in (0x20AC, 0x0161, 0x017E, 0x0192, 0x201A, 0x201E,
                    0x2026, 0x2020, 0x2021, 0x02C6, 0x2030, 0x0160,
                    0x2039, 0x0152, 0x017D, 0x2018, 0x2019, 0x201C,
                    0x201D, 0x2022, 0x2013, 0x2014, 0x02DC, 0x2122,
                    0x0161, 0x203A, 0x0153, 0x017E, 0x0178):
            return True
        # 拼音字母扩展 (U+0100-U+017F) 在Python代码中不应出现
        if 0x0100 <= code <= 0x017F:
            return True
    return False

# 读取损坏文件
with open(SRC, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f'读取 {len(lines)} 行')

fixed_lines = []
fix_count = 0

for i, line in enumerate(lines):
    if has_garbage(line):
        fixed = restore_line(line.rstrip('\n\r'))
        # 清除残余替换字符
        fixed = fixed.replace('\ufffd', '')
        fixed_lines.append(fixed + '\n')
        fix_count += 1
    else:
        fixed_lines.append(line)

print(f'修复了 {fix_count} 行')

result = ''.join(fixed_lines)

# 写出
with open(OUT, 'w', encoding='utf-8') as f:
    f.write(result)
print(f'已写出: {OUT}')

# 语法检查 + 自动修复残余错误
MAX_ITER = 20
for iteration in range(MAX_ITER):
    with open(OUT, 'r', encoding='utf-8') as f:
        content = f.read()
    try:
        ast.parse(content)
        print(f'✅ 第 {iteration} 轮后语法检查通过！')
        break
    except SyntaxError as e:
        err_lines = content.splitlines()
        ln = e.lineno - 1
        bad_line = err_lines[ln] if ln < len(err_lines) else ''
        
        print(f'  轮 {iteration}: line {e.lineno}: {e.msg}')
        print(f'  内容: {ascii(bad_line)[:100]}')
        
        # 尝试简单修复
        if 'invalid character' in e.msg or 'non-printable' in e.msg.lower():
            # 清除此行的非法字符
            fixed_bad = re.sub(r'[\ue000-\uf8ff\ufffd\u20ac\u0100-\u017f]', '', bad_line)
            err_lines[ln] = fixed_bad
            with open(OUT, 'w', encoding='utf-8') as f:
                f.write('\n'.join(err_lines) + '\n')
        elif 'unterminated string' in e.msg:
            # 在当前行末尾添加闭合引号或跳过
            # 尝试找到字符串开始
            if bad_line.count('"') % 2 == 1:
                err_lines[ln] = bad_line + '"'
            elif bad_line.count("'") % 2 == 1:
                err_lines[ln] = bad_line + "'"
            with open(OUT, 'w', encoding='utf-8') as f:
                f.write('\n'.join(err_lines) + '\n')
        else:
            print(f'  未知错误类型，停止自动修复')
            break
else:
    print(f'❌ 经过 {MAX_ITER} 轮后仍有语法错误')

# 最终语法检查
with open(OUT, 'r', encoding='utf-8') as f:
    final_content = f.read()
try:
    ast.parse(final_content)
    print('\n✅ 最终文件语法正确！')
    
    # 统计
    lines_count = final_content.count('\n')
    print(f'文件行数: {lines_count}')
    print(f'文件大小: {len(final_content)} 字符')
except SyntaxError as e:
    print(f'\n❌ 最终文件语法错误 at line {e.lineno}: {e.msg}')
    final_lines = final_content.splitlines()
    start = max(0, e.lineno - 3)
    end = min(len(final_lines), e.lineno + 4)
    for idx in range(start, end):
        marker = '>>>' if idx == e.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(final_lines[idx])}')
