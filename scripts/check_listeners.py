with open('cogs/listeners.py', 'r', encoding='utf-8') as f:
    text = f.read()

import re

for m in re.finditer(r'async def on_voicelink_track_[\w]+', text):
    start = m.start()
    print(text[start:start+400])
    print('='*60)

