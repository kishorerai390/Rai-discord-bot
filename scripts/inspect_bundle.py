with open('frontend/dist/index.html', 'r', encoding='utf-8') as f:
    text = f.read()

import re

# Find script tag
script_match = re.search(r'<script.*?>([\s\S]*?)</script>', text)
if script_match:
    js = script_match.group(1)
    print(f"JS length: {len(js)}")
    # Find all function or var declarations at root of script
    print("Beginning of JS:")
    print(js[:300])

