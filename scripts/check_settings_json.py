import json

with open('settings.json', 'r', encoding='utf-8') as f:
    s = json.load(f)

for k, v in s.items():
    if k not in ('token', 'mongodb_url'):
        print(f"{k}: {v}")

