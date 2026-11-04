import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('voicelink/player.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'requires_fetch=True)' in l:
        print("".join(lines[i:i+60]))
        break

