with open('voicelink/player.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re

for m in re.finditer(r'async def invoke_controller\b', text):
    start = m.start()
    print(text[start:start+600])
    print('='*60)

