import re

with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# The fix_helpers2.py script broke the clamp replacements
# Let me fix by restoring proper clamp -> min/max conversion
# clamp(x, min, max) -> min(max(x, min), max)

# First, revert the broken replacements
content = content.replace('min(max(contrast, 0.05f, 8.0f)', 'clamp(contrast, 0.05f, 8.0f)')
content = content.replace('min(max(tp->purity, 0.0f, 1.0f)', 'clamp(tp->purity, 0.0f, 1.0f)')
content = content.replace('min(max(tp->separationDensity, 0.0f, 1.0f)', 'clamp(tp->separationDensity, 0.0f, 1.0f)')
content = content.replace('min(max(tp->dyeStrength, 0.0f, 2.0f)', 'clamp(tp->dyeStrength, 0.0f, 2.0f)')
content = content.replace('min(max(tp->amount, 0.0f, 1.0f)', 'clamp(tp->amount, 0.0f, 1.0f)')
content = content.replace('min(max(0.05f, 1.0f)', 'max(0.05f, 1.0f)')

# Now properly replace all clamp calls
# Pattern: clamp(x, a, b) -> min(max(x, a), b)
import re

def replace_clamp(match):
    args = match.group(1)
    # Split by comma, respecting parentheses
    parts = []
    current = ''
    depth = 0
    for c in args:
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

content = re.sub(r'clamp\(([^)]+)\)', replace_clamp, content)

# Also need to fix max/min with 3 args that shouldn't be there
# The max(0.05f, x) pattern with 2 args is fine

with open('tools/gen_metal.py', 'w') as f:
    f.write(content)

print('Fixed clamp replacements')