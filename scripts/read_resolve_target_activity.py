import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('music_bot/services/presence_service.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'def resolve_target_activity(' in l:
        print("".join(lines[i:i+60]))
        break

