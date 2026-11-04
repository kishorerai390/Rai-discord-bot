with open('frontend/src/App.tsx', 'r', encoding='utf-8') as f:
    lines = f.readlines()

for i, l in enumerate(lines):
    if l.startswith('  return ('):
        print(f"App component main return is at line {i+1}")
        break

