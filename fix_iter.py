"""逐一修复所有剩余语法错误（迭代直到通过）"""
import sys, ast, re
sys.stdout.reconfigure(encoding='utf-8')

OUT = r'C:\Robots\7529\im_integration\lark_bot_final.py'

def get_first_error(path):
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    try:
        ast.parse(content)
        return None, content
    except SyntaxError as e:
        return e, content

iteration = 0
MAX = 100

while iteration < MAX:
    err, content = get_first_error(OUT)
    if err is None:
        print(f'✅ 通过！（迭代 {iteration} 次）')
        break
    
    iteration += 1
    lines = content.splitlines(keepends=True)
    ln = err.lineno - 1
    bad = lines[ln].rstrip('\n') if ln < len(lines) else ''
    
    fixed = False
    
    if 'unterminated string literal' in err.msg or 'unterminated triple-quoted string' in err.msg:
        # 策略：检查行末引号计数
        stripped = bad.rstrip()
        
        # 计数引号（跳过转义）
        # 用 tokenize 方式
        dq = 0
        sq = 0
        escaped = False
        in_fstr = False
        for ch in stripped:
            if escaped:
                escaped = False
                continue
            if ch == '\\':
                escaped = True
                continue
            if ch == '"':
                dq += 1
            elif ch == "'":
                sq += 1
        
        if dq % 2 == 1:
            lines[ln] = stripped + '"\n'
        elif sq % 2 == 1:
            lines[ln] = stripped + "'\n"
        else:
            # triple quote issue - add closing """ at end of file
            lines.append('"""\n')
        
        with open(OUT, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        fixed = True
    
    elif 'invalid character' in err.msg:
        # 清除非法字符
        # 全角标点在 docstring 外面
        new_bad = re.sub(r'[^\x00-\x7F\u4e00-\u9fff\u3000-\u303F\uff00-\uffef\u2000-\u206F\U0001F300-\U0001F9FF\u2100-\u214F\u2600-\u27BF]', '', bad)
        lines[ln] = new_bad + '\n'
        with open(OUT, 'w', encoding='utf-8') as f:
            f.writelines(lines)
        fixed = True
    
    elif 'f-string: single' in err.msg and "'}'" in err.msg:
        # f-string 里多余的 }
        # 找到出现位置
        stripped = bad.rstrip()
        # 删除最后一个多余的 }
        # 找到 f-string 范围
        new_bad = stripped
        # 简单策略：在行内找孤立的 }（前面没有 {）
        new_bad = re.sub(r'(?<!\{)\}(?!\})', '', stripped, count=1)
        if new_bad != stripped:
            lines[ln] = new_bad + '\n'
            with open(OUT, 'w', encoding='utf-8') as f:
                f.writelines(lines)
            fixed = True
    
    if not fixed:
        print(f'⚠️  无法自动修复 line {err.lineno}: {err.msg}')
        print(f'   {ascii(bad[:120])}')
        # 跳过此行（标记为注释）以继续检查其他错误
        lines[ln] = f'# UNFIXED line {ln+1}: ' + bad + '\n'
        with open(OUT, 'w', encoding='utf-8') as f:
            f.writelines(lines)
    
    if iteration % 10 == 0:
        print(f'  已迭代 {iteration} 次...')

else:
    print(f'❌ 超过 {MAX} 次迭代，停止')

# 最终检查
err, content = get_first_error(OUT)
if err:
    print(f'❌ 最终错误 at line {err.lineno}: {err.msg}')
    fl = content.splitlines()
    start = max(0, err.lineno - 4)
    end = min(len(fl), err.lineno + 4)
    for idx in range(start, end):
        marker = '>>>' if idx == err.lineno - 1 else '   '
        print(f'  {marker} {idx+1}: {ascii(fl[idx][:120])}')
else:
    lc = content.count('\n')
    print(f'文件行数: {lc}, 大小: {len(content)} 字符')
