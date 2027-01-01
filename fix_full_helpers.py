import re

with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# Find the helpers section and replace it entirely
start_marker = "# --- 7. Helper functions (MUST come before first use) ---"
end_marker = "# --- 8."

start_idx = content.find(start_marker)
end_idx = content.find(end_marker)

if start_idx == -1 or end_idx == -1:
    print("Could not find markers")
    exit(1)

print(f"Found helpers section: {start_idx} to {end_idx}")

# Read the corrected helpers from a separate file to avoid quoting issues
with open('canonical_helpers_fixed.metal', 'r') as f:
    metal_helpers = f.read()

# Fix the metal helpers: replace fmaxf->max, log2f->log2, exp2f->exp2, etc.
# Also fix clamp -> min(max(...), ...)
metal_helpers = metal_helpers.replace('fmaxf(', 'max(')
metal_helpers = metal_helpers.replace('log2f(', 'log2(')
metal_helpers = metal_helpers.replace('exp2f(', 'exp2(')
metal_helpers = metal_helpers.replace('fminf(', 'min(')
metal_helpers = metal_helpers.replace('powf(', 'pow(')
metal_helpers = metal_helpers.replace('sqrtf(', 'sqrt(')
metal_helpers = metal_helpers.replace('sinf(', 'sin(')
metal_helpers = metal_helpers.replace('cosf(', 'cos(')
metal_helpers = metal_helpers.replace('tanf(', 'tan(')
metal_helpers = metal_helpers.replace('asinf(', 'asin(')
metal_helpers = metal_helpers.replace('acosf(', 'acos(')
metal_helpers = metal_helpers.replace('atanf(', 'atan(')
metal_helpers = metal_helpers.replace('atan2f(', 'atan2(')
metal_helpers = metal_helpers.replace('floorf(', 'floor(')
metal_helpers = metal_helpers.replace('ceilf(', 'ceil(')
metal_helpers = metal_helpers.replace('fabsf(', 'fabs(')
metal_helpers = metal_helpers.replace('fmodf(', 'fmod(')
metal_helpers = metal_helpers.replace('roundf(', 'round(')
metal_helpers = metal_helpers.replace('truncf(', 'trunc(')
metal_helpers = metal_helpers.replace('rintf(', 'rint(')

# Fix clamp calls: clamp(x, a, b) -> min(max(x, a), b)
import re
def replace_clamp(match):
    args_str = match.group(1)
    # Split by comma at top level
    parts = []
    current = ''
    depth = 0
    for c in args_str:
        if c == '(':
            depth += 1
            current += c
        elif c == ')':
            depth -= 1
            current += c
        elif c == ',' and depth == 0:
            parts.append(current.strip())
            current = ''
        else:
            current += c
    if current:
        parts.append(current.strip())
    
    if len(parts) == 3:
        x, a, b = parts
        return f'min(max({x}, {a}), {b})'
    return match.group(0)

metal_helpers = re.sub(r'clamp\(([^)]+)\)', replace_clamp, metal_helpers)

# Remove the duplicate structs at the end (DyeTransferParams, DyeTransferConstants for DyeIII/DyeIV)
# Find where the DyeIII/DyeIV compatibility code starts
lines = metal_helpers.split('\n')
new_lines = []
skip = False
for line in lines:
    if '// DyeTransferParams for DyeIII/DyeIV' in line:
        skip = True
    if skip and 'inline void dyeTransferPixel' in line and 'DyeTransferConstants' in line:
        skip = False
        continue
    if not skip:
        new_lines.append(line)

metal_helpers = '\n'.join(new_lines)

# Build the new helpers section
new_helpers = '''# --- 7. Helper functions (MUST come before first use) ---
# Only include canonical helpers from dye_transfer_filmlab.h - NO duplicate structs
helpers = ''' + '"""' + '\n' + metal_helpers + '\n' + '"""'

# Replace the helpers section
new_content = content[:start_idx] + new_helpers + content[end_idx:]

with open('tools/gen_metal.py', 'w') as f:
    f.write(new_content)

print("Replaced helpers section successfully")