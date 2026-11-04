with open('frontend/src/App.tsx', 'r', encoding='utf-8') as f:
    text = f.read()

import re

for m in re.finditer(r'<MobileMusicApp\b[\s\S]*?>', text):
    print("Found MobileMusicApp usage:")
    print(m.group(0))

for m in re.finditer(r'\bisMobile\b', text):
    line_no = text[:m.start()].count('\n') + 1
    print(f"isMobile used at line {line_no}")

