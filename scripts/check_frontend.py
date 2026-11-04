import os
import re

for root, dirs, files in os.walk('frontend/src'):
    for f in files:
        if f.endswith(('.tsx', '.ts')):
            path = os.path.join(root, f)
            with open(path, 'r', encoding='utf-8') as fh:
                content = fh.read()
                imports = re.findall(r'import\s+.*?from\s+[\'"](.*?)[\'"]', content)
                for imp in imports:
                    if imp.startswith('.'):
                        print(f"{f} -> {imp}")

