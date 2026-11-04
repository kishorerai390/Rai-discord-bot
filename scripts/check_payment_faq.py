with open('web/payment_api.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'Why does' in l or 'MusicMaid' in l or 'Administrator permissions' in l:
        print(f"L{i+1}: {l.strip()}")

