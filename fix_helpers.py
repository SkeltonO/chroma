import re

with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

lines = content.split('\n')
start = None
end = None
for i, line in enumerate(lines):
    if '// DyeTransferConstants for DyeIII/DyeIV' in line:
        start = i
    if '// Canonical buildDyeTransferConstants for Two-Strip' in line:
        end = i
        break

if start is not None and end is not None:
    print(f'Start line: {start}, End line: {end}')
    new_lines = lines[:start] + lines[end:]
    with open('tools/gen_metal.py', 'w') as f:
        f.write('\n'.join(new_lines))
    print('Removed old compatibility code')
else:
    print('Could not find boundaries')
    if start is not None:
        print(f'Found start at line {start}: {lines[start]}')
    if end is not None:
        print(f'Found end at line {end}: {lines[end]}')