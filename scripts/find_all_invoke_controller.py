import os
import re

for root, dirs, files in os.walk('.'):
    if 'node_modules' in root or '.git' in root or '.venv' in root:
        continue
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fh:
                lines = fh.readlines()
                for i, l in enumerate(lines):
                    if 'invoke_controller' in l:
                        print(f"{p}:{i+1}: {l.strip()}")

