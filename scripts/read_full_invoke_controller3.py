import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('voicelink/player.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'async def invoke_controller(' in l:
        print("".join(lines[i+65:i+130]))
        break

