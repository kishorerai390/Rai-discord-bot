import os

for root, dirs, files in os.walk('cogs'):
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fh:
                c = fh.read()
                if 'def play(' in c or 'app_commands.command(name="play"' in c or "name='play'" in c:
                    print(f"Found play command in {p}")

