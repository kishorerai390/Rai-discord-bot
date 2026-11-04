import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('voicelink/player.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'def build_embed(' in l:
        print(f"build_embed at L{i+1}:")
        print("".join(lines[i:i+50]))
        print("="*60)

