import os

with open('frontend/src/App.tsx', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print('Checking App.tsx lines...')
# Let's inspect the component App body
app_start = -1
for i, line in enumerate(lines):
    if 'export default function App(' in line:
        app_start = i
        break

print(f"App function starts at line {app_start + 1}")

# Let's collect all `const` and `let` declared directly in App component
import re
declared_vars = {}
for i in range(app_start, len(lines)):
    line = lines[i]
    m = re.match(r'^\s*(?:const|let)\s+(\w+)\b', line)
    if m:
        var_name = m.group(1)
        if var_name not in declared_vars:
            declared_vars[var_name] = i + 1

# Check for uses of those variables BEFORE their line number
issues = []
for var_name, decl_line in declared_vars.items():
    # Only check within App function before decl_line
    for i in range(app_start, decl_line - 1):
        line = lines[i]
        # Ignore comments
        clean_line = line.split('//')[0].strip()
        if re.search(r'\b' + re.escape(var_name) + r'\b', clean_line):
            # Check if it was in a callback or effect definition or accessed immediately
            issues.append((var_name, decl_line, i + 1, clean_line))

print(f"Total declared vars checked: {len(declared_vars)}")
print(f"Found {len(issues)} references before declaration:")
for var_name, decl_line, ref_line, text in issues:
    print(f"Var '{var_name}' declared on L{decl_line}, but referenced on L{ref_line}: {text[:80]}")

