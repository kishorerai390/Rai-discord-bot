with open('frontend/src/pages/PremiumPage.tsx', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if 'Administrator' in l or 'Why does' in l or 'FAQ' in l:
        print(f"L{i+1}: {l.strip()[:100]}")

