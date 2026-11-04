import os

for root, dirs, files in os.walk('.'):
    if 'node_modules' in root or '.git' in root or '.venv' in root:
        continue
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fh:
                c = fh.read()
                if 'change_controller' in c:
                    print(f"Found change_controller in {p}")

