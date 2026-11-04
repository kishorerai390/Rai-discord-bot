with open('frontend/src/App.tsx', 'r', encoding='utf-8') as f:
    text = f.read()

lines = text.split('\n')

# Find what is executed at the top-level of the component function App()
# before the `return (` statement.
import re

app_start = -1
for i, line in enumerate(lines):
    if 'export default function App(' in line:
        app_start = i
        break

# Look at lines from app_start to the return statement of App
# Find all hook calls and declarations
render_lines = []
for i in range(app_start, len(lines)):
    line = lines[i]
    if line.strip().startswith('return ('):
        print(f"return statement at line {i+1}")
        break
    render_lines.append((i+1, line))

print(f"Top-level render lines: {len(render_lines)}")

