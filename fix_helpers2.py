import re

with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# Remove the duplicate buildDyeTransferConstants_TwoStrip function (lines 619-700ish)
# Find the start and end of this duplicate function
lines = content.split('\n')
start = None
end = None
for i, line in enumerate(lines):
    if '// Canonical buildDyeTransferConstants for Two-Strip' in line:
        start = i
    if start is not None and i > start and line.strip() == '}':
        # Check if this is the end of the function (next line is empty or starts with // or inline)
        if i + 1 < len(lines) and (lines[i+1].strip() == '' or lines[i+1].startswith('//') or lines[i+1].startswith('inline') or lines[i+1].startswith('struct')):
            end = i
            break

if start is not None and end is not None:
    print(f'Removing duplicate function: lines {start}-{end}')
    new_lines = lines[:start] + lines[end+1:]
    content = '\n'.join(new_lines)
    with open('tools/gen_metal.py', 'w') as f:
        f.write(content)
    print('Removed duplicate')
else:
    print(f'Could not find: start={start}, end={end}')

# Now fix all clamp calls to use precise::clamp or min/max
# Also fix max/min to use proper Metal functions
# Actually in Metal, we can use fmin/fmax or min/max from metal namespace
# Let's replace clamp(x, min, max) with min(max(x, min), max)
# And ensure max/min use the metal namespace

content = content.replace('clamp(', 'min(max(')
content = content.replace(', 0.0f, 1.0f)', ', 1.0f), 0.0f)')
content = content.replace(', 0.0f, 2.0f)', ', 2.0f), 0.0f)')
content = content.replace(', 0.0f, 1.0f)', ', 1.0f), 0.0f)')

# Fix max(0.05f, x) -> max(x, 0.05f) is fine, max is available in Metal
# But we need to ensure it's the metal::max not std::max

# Also need to fix exp() calls - should be exp2() for base-2
# Actually in the canonical code, exp() is used for natural exponential
# In Metal, exp() is available as metal::exp or precise::exp

with open('tools/gen_metal.py', 'w') as f:
    f.write(content)
print('Fixed clamp calls')