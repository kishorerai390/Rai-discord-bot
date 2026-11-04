import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('voicelink/player.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i in range(1180, 1225):
    print(f"L{i+1}: {lines[i]}", end="")

