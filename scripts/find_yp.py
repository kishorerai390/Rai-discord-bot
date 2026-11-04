with open('frontend/dist/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

import re

# Find all occurrences of yp as identifier with surrounding 200 characters
for m in re.finditer(r'\byp\b', text):
    start = max(0, m.start() - 100)
    end = min(len(text), m.end() + 100)
    print(f"Index {m.start()}:")
    print(text[start:end])
    print("=" * 60)

