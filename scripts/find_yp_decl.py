with open('frontend/dist/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

import re

for m in re.finditer(r'(?:const|let|var|function)\s+yp\b', text):
    print(f"Match: '{m.group(0)}' at {m.start()}")

