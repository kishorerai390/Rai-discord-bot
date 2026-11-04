import sys
sys.stdout.reconfigure(encoding='utf-8')

with open('cogs/task.py', 'r', encoding='utf-8') as f:
    text = f.read()

print("--- cogs/task.py ---")
print(text[:1000])

with open('music_bot/services/presence_service.py', 'r', encoding='utf-8') as f:
    text2 = f.read()

print("--- music_bot/services/presence_service.py ---")
print(text2[:1000])

