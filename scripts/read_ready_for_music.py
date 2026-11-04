import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('voicelink/player.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'Ready for music' in l:
        print(f"L{i+1}:")
        print("".join(lines[max(0, i-10):min(len(lines), i+30)]))
        print("="*60)

