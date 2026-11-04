import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('cogs/basic.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'async def play(' in l:
        print("".join(lines[i:i+80]))
        break
