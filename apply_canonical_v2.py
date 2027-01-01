#!/usr/bin/env python3
"""
Replace gen_metal.py helpers section with canonical implementations from canonical_helpers.metal,
but only the functions, not the struct definitions (which are already in the structs section).
"""

# Read canonical helpers
with open('canonical_helpers.metal', 'r') as f:
    canonical = f.read()

# Read gen_metal.py
with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# Find the helpers section
start_marker = "# --- 7. Helper functions (MUST come before first use) ---"
helpers_start = content.find("helpers = '''", content.find(start_marker))
if helpers_start == -1:
    print("ERROR: helpers = ''' not found")
    exit(1)

end_helpers = content.find("'''", content.find("helpers = '''") + len("helpers = '''"))
if end_helpers == -1:
    print("ERROR: closing ''' not found")
    exit(1)

end_block = content.find("# Insert helpers before first inline function", end_helpers)
if end_block == -1:
    print("ERROR: insert_pos marker not found")
    exit(1)

# Extract only the function implementations from canonical_helpers.metal
# Skip struct definitions
lines = canonical.split('\n')
filtered_lines = []
skip_until = None
for line in lines:
    stripped = line.strip()
    # Skip struct definitions
    if stripped.startswith('struct '):
        skip_until = 'struct'
        continue
    if skip_until == 'struct':
        if stripped == '};':
            skip_until = None
        continue
    # Also skip constant struct definitions
    if stripped.startswith('constant float ') and '[' in line and ']' in line and '=' in line:
        # This is a constant array definition, skip
        # But we need to handle multi-line arrays
        skip_until = 'const_array'
        continue
    if skip_until == 'const_array':
        if stripped.endswith('};'):
            skip_until = None
        continue
    filtered_lines.append(line)

canonical_functions = '\n'.join(filtered_lines)

# Also fix common issues
canonical_functions = canonical_functions.replace('exp2f(', 'exp2(')
canonical_functions = canonical_functions.replace('fmaxf(', 'fmax(')

new_content = content[:content.find("helpers = '''", content.find("# --- 7. Helper functions"))] + "helpers = '''\\n" + canonical_functions + "\\n'''" + content[content.find("# Insert helpers before first inline function", content.find("helpers = '''")):]

with open('tools/gen_metal.py', 'w') as f:
    f.write(new_content)

print("gen_metal.py helpers section replaced successfully")