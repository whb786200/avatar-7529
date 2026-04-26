import sys
sys.stdout.reconfigure(encoding='utf-8')
PATH = r'C:\Robots\7529\im_integration\lark_bot_final.py'

with open(PATH, 'r', encoding='utf-8') as f:
    lines = f.readlines()

fixes = {
    1104: '            print("[Lark] 文件客户端未初始化")\n',
    1126: '            print("[Lark] 文件客户端未初始化")\n',
    1149: '            print("[Lark] 文件客户端未初始化")\n',
    1185: '            print("[Lark] TTS API 未配置")\n',
}

for ln, new_val in fixes.items():
    lines[ln - 1] = new_val
    print(f'Fixed line {ln}')

with open(PATH, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print('Done')
