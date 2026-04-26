import sys, re
sys.stdout.reconfigure(encoding='utf-8')

with open(r'C:\Robots\7529\im_integration\lark_bot_final.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

patt = re.compile(r'\?[)"\',}\]\\]')
patt2 = re.compile(r'\?$')

problems = []
for i, line in enumerate(lines, 1):
    stripped = line.rstrip()
    if '?' not in stripped:
        continue
    if patt.search(stripped) or patt2.search(stripped):
        problems.append((i, stripped))

with open(r'C:\Robots\7529\problem_lines.txt', 'w', encoding='utf-8') as out:
    out.write(f'Total: {len(problems)}\n')
    for ln, text in problems:
        out.write(f'Line {ln}: {ascii(text[:120])}\n')

print(f'Found {len(problems)} problem lines -> problem_lines.txt')
