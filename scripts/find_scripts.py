with open('frontend/dist/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

import re

scripts = list(re.finditer(r'<script([\s\S]*?)>([\s\S]*?)</script>', text))
print(f"Total script tags: {len(scripts)}")
for i, s in enumerate(scripts):
    attrs = s.group(1)
    body = s.group(2)
    print(f"Script #{i+1}: attrs={attrs.strip()}, len={len(body)}")

