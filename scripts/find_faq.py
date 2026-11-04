import os

for root, dirs, files in os.walk('.'):
    if 'node_modules' in root or '.git' in root or '.venv' in root:
        continue
    for f in files:
        if f.endswith(('.tsx', '.ts', '.py', '.json', '.html', '.md')):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fh:
                c = fh.read()
                if 'Why does' in c and 'exist' in c:
                    print(f"Found in {p}")

