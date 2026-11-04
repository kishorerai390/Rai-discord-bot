import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('cogs/task.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'change_presence' in l or 'presence' in l.lower() or 'activity' in l.lower():
        print(f"L{i+1}: {l.strip()}")

