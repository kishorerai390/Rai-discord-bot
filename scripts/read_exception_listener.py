import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('cogs/listeners.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'async def on_voicelink_track_exception(' in l:
        print("".join(lines[i:i+60]))
        break

