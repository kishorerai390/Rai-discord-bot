with open('frontend/src/pages/PremiumPage.tsx', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'MusicMaid' in l:
        print(f"L{i+1}: {l.strip()}")

