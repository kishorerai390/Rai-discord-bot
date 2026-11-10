import pathlib, sys, subprocess, os
root = pathlib.Path(r"f:/Bot-Staging")
errors = []
for py in root.rglob('*.py'):
    try:
        subprocess.check_output([sys.executable, '-m', 'py_compile', str(py)], stderr=subprocess.STDOUT)
    except subprocess.CalledProcessError as e:
        errors.append((py, e.output.decode()))
if errors:
    for path, out in errors:
        print(f'ERROR in {path}:')
        print(out)
else:
    print('All Python files compiled successfully.')

