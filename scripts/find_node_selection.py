import os

for root, dirs, files in os.walk('voicelink'):
    for f in files:
        if f.endswith('.py'):
            p = os.path.join(root, f)
            with open(p, 'r', encoding='utf-8', errors='ignore') as fh:
                c = fh.read()
                if 'get_best_node' in c or 'get_node' in c:
                    print(f"Node selection in {p}")

