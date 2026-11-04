import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('voicelink/pool.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'def get_best_node(' in l or 'def get_node(' in l:
        print("".join(lines[i:i+40]))
        print("="*60)

