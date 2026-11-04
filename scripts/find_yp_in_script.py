with open('frontend/dist/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

import re

scripts = list(re.finditer(r'<script([\s\S]*?)>([\s\S]*?)</script>', text))
body = scripts[1].group(2)

yp_indices = [m.start() for m in re.finditer(r'\byp\b', body)]
print('yp indices in Script 2:', yp_indices)

for idx in yp_indices:
    print('--- AT INDEX', idx, '---')
    print(body[max(0, idx - 150):min(len(body), idx + 150)])

