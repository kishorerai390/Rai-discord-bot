import os
import re
import sys

# Set stdout encoding
sys.stdout.reconfigure(encoding='utf-8')

for root, dirs, files in os.walk('frontend/src'):
    for f in files:
        if f.endswith(('.tsx', '.ts')):
            path = os.path.join(root, f)
            with open(path, 'r', encoding='utf-8', errors='ignore') as fh:
                lines = fh.readlines()

            declared_vars = {}
            for i, line in enumerate(lines):
                m = re.match(r'^\s*(?:const|let)\s+(\w+)\b', line)
                if m:
                    var_name = m.group(1)
                    if var_name not in declared_vars:
                        declared_vars[var_name] = i + 1

            for var_name, decl_line in declared_vars.items():
                for i in range(0, decl_line - 1):
                    line = lines[i]
                    clean = line.split('//')[0].strip()
                    if re.search(r'\b' + re.escape(var_name) + r'\b', clean):
                        # Hook dependency array or direct call or assignment
                        if ('[' in clean and ']' in clean and var_name in clean) or re.search(r'=\s*' + re.escape(var_name) + r'\b', clean) or re.search(r'\b' + re.escape(var_name) + r'\(', clean):
                            print(f"{f}: Var '{var_name}' (L{decl_line}) used at L{i+1}: {clean[:60]}")
