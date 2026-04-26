import sys, ast, re
sys.stdout.reconfigure(encoding='utf-8')
PATH = r'C:\Robots\7529\im_integration\lark_bot_final.py'

for iteration in range(60):
    with open(PATH, 'r', encoding='utf-8') as f:
        content = f.read()
    try:
        ast.parse(content)
        print(f'PASS after {iteration} iterations')
        print(f'Lines: {content.count(chr(10))}')
        break
    except SyntaxError as e:
        cur = content.splitlines(keepends=True)
        ln = e.lineno - 1
        bad = cur[ln].rstrip('\n') if ln < len(cur) else ''
        if 'unterminated string literal' in e.msg:
            s = bad.rstrip()
            no_esc = re.sub(r'\\["\x27]', '', s)
            dq = no_esc.count('"')
            sq = no_esc.count("'")
            if dq % 2 == 1:
                cur[ln] = s + '"\n'
            elif sq % 2 == 1:
                cur[ln] = s + "'\n"
            with open(PATH, 'w', encoding='utf-8') as f:
                f.writelines(cur)
        elif 'invalid character' in e.msg:
            cur[ln] = re.sub(r'[\u2103]', '', bad) + '\n'
            with open(PATH, 'w', encoding='utf-8') as f:
                f.writelines(cur)
        elif "closing parenthesis" in e.msg:
            break
        else:
            print(f'STOP line {e.lineno}: {e.msg[:60]}')
            break
else:
    with open(PATH, 'r', encoding='utf-8') as f:
        fc = f.read()
    try:
        ast.parse(fc)
        print('PASS')
    except SyntaxError as e:
        print(f'FINAL ERR line {e.lineno}: {e.msg}')
        fl = fc.splitlines()
        for idx in range(max(0,e.lineno-4), min(len(fl),e.lineno+4)):
            m = '>>>' if idx == e.lineno-1 else '   '
            print(f'{m} {idx+1}: {ascii(fl[idx][:100])}')
