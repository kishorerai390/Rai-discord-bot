with open('web/rai_music_ui.py', 'r', encoding='utf-8') as f:
    c = f.read()
print('web/rai_music_ui.py length:', len(c))
print('first 500 chars:')
print(c[:500])

with open('web/ui.py', 'r', encoding='utf-8') as f:
    c2 = f.read()
print('web/ui.py length:', len(c2))
print('first 500 chars:')
print(c2[:500])

