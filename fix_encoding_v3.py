"""
正确的修复脚本
乱码原因：原始 UTF-8 文件 → 被当成 GBK 读取 → 错误 Unicode → 被当成 UTF-8 保存
还原公式：乱码字符.encode('gbk').decode('utf-8')
"""
import sys, re, ast
sys.stdout.reconfigure(encoding='utf-8')

SRC = r'C:\Robots\7529\im_integration\lark_bot.py'
OUT = r'C:\Robots\7529\im_integration\lark_bot_rebuilt.py'

# 读取损坏文件（UTF-8编码，内容是GBK误解码的乱码）
with open(SRC, 'r', encoding='utf-8') as f:
    content = f.read()

print(f'文件大小: {len(content)} 字符, {len(content.splitlines())} 行')

def try_fix_char_sequence(s):
    """
    尝试还原一段乱码字符串：
    每次取1-4个字符，encode('gbk'), decode('utf-8') 尝试恢复
    """
    result = []
    i = 0
    chars = s
    
    while i < len(chars):
        # 尝试从当前位置取不同长度的GBK字符序列
        fixed = False
        for length in range(4, 0, -1):
            if i + length > len(chars):
                continue
            chunk = chars[i:i+length]
            try:
                raw = chunk.encode('gbk')
                recovered = raw.decode('utf-8')
                result.append(recovered)
                i += length
                fixed = True
                break
            except (UnicodeEncodeError, UnicodeDecodeError):
                continue
        
        if not fixed:
            # 无法修复的字符，保留原样（通常是正确的ASCII）
            result.append(chars[i])
            i += 1
    
    return ''.join(result)

# 判断一个字符是否可能是乱码（不在常见Unicode平面的奇怪字符）
def looks_like_garbage(c):
    code = ord(c)
    # 私有区字符
    if 0xE000 <= code <= 0xF8FF:
        return True
    # 替换字符
    if code == 0xFFFD:
        return True
    # 欧元符号在代码中不应出现（乱码产物）
    if code == 0x20AC:
        return True
    # 某些拼音扩展字母出现在乱码中
    if 0x0100 <= code <= 0x017F:
        return True
    # 某些CJK兼容字符（U+3400-U+4DBF）有时是乱码
    # 不处理，因为可能是正常注释
    return False

def has_garbage_chars(s):
    return any(looks_like_garbage(c) for c in s)

def is_likely_garbled_chinese(c):
    """判断一个字符是否可能是被误解码的中文（GBK→UTF-8乱码）"""
    code = ord(c)
    # 这些Unicode段常见于GBK字节被UTF-8误解码
    # GBK高字节 0x81-0xFE → UTF-8 3字节序列 → 某些CJK字符
    if 0x4E00 <= code <= 0x9FFF:  # 基本CJK - 可能是正确也可能是乱码
        return True
    if 0x9000 <= code <= 0x9FFF:  # 较高的CJK区域 - 更可能是乱码
        return True
    if 0xE000 <= code <= 0xF8FF:  # 私有区 - 肯定是乱码
        return True
    return False

# 策略：对每一行，尝试修复乱码
# 先扫描出所有需要修复的字符范围

print('开始修复...')

# 按行处理
lines = content.splitlines(keepends=True)
fixed_lines = []
fix_count = 0

for line_no, line in enumerate(lines, 1):
    if not has_garbage_chars(line):
        # 检查是否含有 GBK 误解码的中文（需要整行尝试恢复）
        fixed_lines.append(line)
        continue
    
    # 这行有乱码字符，尝试修复
    fixed = try_fix_char_sequence(line.rstrip('\n\r'))
    # 去掉还原后仍残留的私有区字符
    fixed = re.sub(r'[\ue000-\uf8ff\ufffd]', '', fixed)
    fixed_lines.append(fixed + (line[-1] if line[-1] in '\n\r' else '\n'))
    fix_count += 1
    
    if line_no <= 200 or line_no % 100 == 0:
        pass  # 不打印，太多了

print(f'修复了 {fix_count} 行（含私有区字符的行）')

rebuilt = ''.join(fixed_lines)

# 现在还需要处理没有私有区字符但仍然是 GBK 误解码的中文字符
# 这类字符仍在正常 CJK 范围（U+4E00-U+9FFF），但不是正确的中文
# 判断依据：连续的奇怪 CJK 字符（如 鍥炵瓟）GBK→UTF-8 可以成功解码
# 并且结果是有意义的中文

# 对所有行再做一次 GBK 还原尝试
lines2 = rebuilt.splitlines(keepends=True)
fixed_lines2 = []
fix_count2 = 0

# 需要识别的模式：GBK 2字节对被 UTF-8 3字节解码
# GBK 字节范围 0x81-0xFE + 0x40-0xFE（除0x7F）
# UTF-8 3字节：E8 xx xx 等
# 这类字符在 CJK 范围 U+4E00 - U+9FFF

for line in lines2:
    # 尝试对整行做 GBK 还原
    try:
        # 把每个 CJK 字符尝试 encode gbk
        # 如果某段 GBK 字节能被 UTF-8 解码为正常汉字，说明是乱码
        result = try_fix_char_sequence(line.rstrip('\n\r'))
        result = re.sub(r'[\ue000-\uf8ff\ufffd]', '', result)
        fixed_lines2.append(result + (line[-1] if line.endswith('\n') else ''))
        if result != line.rstrip('\n\r'):
            fix_count2 += 1
    except:
        fixed_lines2.append(line)

print(f'第二轮修复了 {fix_count2} 行（GBK误解码的CJK字符）')
rebuilt2 = ''.join(fixed_lines2)

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(rebuilt2)

print(f'已写出: {OUT}')

# 语法检查
try:
    ast.parse(rebuilt2)
    print('✅ 语法检查通过！')
except SyntaxError as e:
    print(f'❌ 语法错误 at line {e.lineno}: {e.msg}')
    r_lines = rebuilt2.splitlines()
    start = max(0, e.lineno - 3)
    end = min(len(r_lines), e.lineno + 4)
    for idx in range(start, end):
        marker = '>>>' if idx == e.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(r_lines[idx])}')
