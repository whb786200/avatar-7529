"""
精确修复剩余所有语法错误
通过逐一扫描特定模式来修复
"""
import sys, re, ast
sys.stdout.reconfigure(encoding='utf-8')

OUT = r'C:\Robots\7529\im_integration\lark_bot_final.py'

# 先从原始修复文件重新开始
import subprocess
subprocess.run([sys.executable, r'C:\Robots\7529\fix_v5.py'], check=True)

with open(OUT, 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f'行数: {len(lines)}')

# ── 精确修复模式 ──────────────────────────────────────────────────────

changes = 0

for i, line in enumerate(lines):
    stripped = line.rstrip('\n')
    
    # 模式1：print("...?) → print("...") 
    # 引号不平衡（末尾 ? 前是字符串结尾）
    m = re.match(r'^(\s*)(print\(")(.+?)\?\)(\s*)$', stripped)
    if m:
        indent, prefix, content, trail = m.groups()
        lines[i] = f'{indent}{prefix}{content}")\n'
        changes += 1
        continue
    
    m = re.match(r'^(\s*)(print\(f")(.+?)\?\)(\s*)$', stripped)
    if m:
        indent, prefix, content, trail = m.groups()
        lines[i] = f'{indent}{prefix}{content}")\n'
        changes += 1
        continue
    
    # 模式2：send_text(..., "...?) → send_text(..., "...")
    m = re.match(r'^(\s*)(.*?", ")(.+?)\?\)(\s*)$', stripped)
    if m and not '# ' in stripped[:m.start(3)]:
        indent, prefix, content, trail = m.groups()
        lines[i] = f'{indent}{prefix}{content}")\n'
        changes += 1
        continue
    
    # 模式3：if text in ["/...?, 
    # 用正确的命令替换
    if re.search(r'if text in \[.*\?.*compress', stripped):
        indent = len(stripped) - len(stripped.lstrip())
        lines[i] = ' ' * indent + 'if text in ["/压缩", "/compress"]:\n'
        changes += 1
        continue
    
    # 模式4：行末孤立的 ? (接近字符串末尾，引号不平衡时)
    # 统计引号
    if '?' in stripped:
        # 数引号
        no_esc = re.sub(r'\\["\']', '', stripped)
        dq = no_esc.count('"')
        if dq % 2 == 1 and stripped.rstrip().endswith('?'):
            lines[i] = stripped.rstrip()[:-1] + '\n'
            changes += 1
            continue
        if dq % 2 == 1 and stripped.rstrip().endswith('?)'):
            lines[i] = stripped.rstrip()[:-2] + '")\n'
            changes += 1
            continue
        if dq % 2 == 1 and stripped.rstrip().endswith('?,'):
            lines[i] = stripped.rstrip()[:-2] + '",\n'
            changes += 1
            continue
        if dq % 2 == 1 and stripped.rstrip().endswith('?})'):
            lines[i] = stripped.rstrip()[:-3] + '"})\n'
            changes += 1
            continue
        if dq % 2 == 1 and stripped.rstrip().endswith('?"'):
            lines[i] = stripped.rstrip()[:-2] + '""\n'
            changes += 1
            continue

print(f'模式修复了 {changes} 行')

with open(OUT, 'w', encoding='utf-8') as f:
    f.writelines(lines)

# ── 迭代修复剩余 unterminated string ──────────────────────────────────

for iteration in range(50):
    with open(OUT, 'r', encoding='utf-8') as f:
        content = f.read()
    try:
        ast.parse(content)
        print(f'✅ 第 {iteration} 轮后语法通过！')
        break
    except SyntaxError as e:
        cur_lines = content.splitlines(keepends=True)
        ln = e.lineno - 1
        bad = cur_lines[ln].rstrip('\n') if ln < len(cur_lines) else ''
        
        print(f'轮{iteration}: line {e.lineno}: {e.msg[:50]}')
        
        if 'unterminated string literal' in e.msg:
            stripped = bad.rstrip()
            no_esc = re.sub(r'\\["\']', '', stripped)
            dq = no_esc.count('"')
            sq = no_esc.count("'")
            if dq % 2 == 1:
                cur_lines[ln] = stripped + '"\n'
            elif sq % 2 == 1:
                cur_lines[ln] = stripped + "'\n"
            with open(OUT, 'w', encoding='utf-8') as f:
                f.writelines(cur_lines)
        
        elif 'invalid character' in e.msg:
            # 找出具体是哪个字符，只在代码上下文（非字符串内）清除
            cur_lines[ln] = re.sub(r'(?<!["\'])[^\x00-\x7F\u4e00-\u9fff\u3000-\u303F\uff00-\uffef\U0001F300-\U0001F9FF\u2103\u2019\u201c\u201d]', '', bad) + '\n'
            with open(OUT, 'w', encoding='utf-8') as f:
                f.writelines(cur_lines)
        
        elif 'f-string' in e.msg and "'}'" in e.msg:
            # 删除行中孤立的 }
            cur_lines[ln] = re.sub(r'(?<!\{)\}(?=[^{}\n]*$)', '', bad, count=1) + '\n'
            with open(OUT, 'w', encoding='utf-8') as f:
                f.writelines(cur_lines)
        
        elif 'closing parenthesis' in e.msg and 'does not match' in e.msg:
            # 括号不匹配，跳过（很复杂，留到下一轮）
            # 找到 {} 不匹配的地方
            if ']' in bad and '{' in bad:
                fixed_bad = bad.replace(']', '}', 1)
                cur_lines[ln] = fixed_bad + '\n'
            elif '}' in bad and '[' in bad:
                fixed_bad = bad.replace('}', ']', 1)
                cur_lines[ln] = fixed_bad + '\n'
            with open(OUT, 'w', encoding='utf-8') as f:
                f.writelines(cur_lines)
        
        else:
            print(f'  跳过: {ascii(bad[:80])}')
            # 无法处理，打补丁
            if 'expected an indented block' in e.msg or 'unexpected indent' in e.msg:
                pass  # 这些是级联错误，修好上面的就会消失
            break

# ── 最终检查 ──────────────────────────────────────────────────────────
with open(OUT, 'r', encoding='utf-8') as f:
    fc = f.read()
try:
    ast.parse(fc)
    print(f'\n✅ 最终语法正确！行数: {fc.count(chr(10))}')
except SyntaxError as e:
    print(f'\n❌ 最终错误 at line {e.lineno}: {e.msg}')
    fl = fc.splitlines()
    start = max(0, e.lineno - 4)
    end = min(len(fl), e.lineno + 4)
    for idx in range(start, end):
        marker = '>>>' if idx == e.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(fl[idx][:120])}')
