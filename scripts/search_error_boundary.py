import os

for root, dirs, files in os.walk('.'):
    if 'node_modules' in root or '.git' in root or '.venv' in root:
        continue
    for f in files:
        if f.endswith(('.tsx', '.ts', '.py', '.js', '.html')):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fh:
                c = fh.read()
                if 'temporary display error occurred' in c or 'Reset State' in c:
                    print('Found in:', p)

