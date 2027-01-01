#!/usr/bin/env python3
"""
Replace gen_metal.py helpers section with canonical implementations
"""
import re

# Read canonical helpers
with open('canonical_helpers.metal', 'r') as f:
    canonical_helpers = f.read()

# Read current gen_metal.py
with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# Find the helpers section
start_marker = '# --- 7. Helper functions (MUST come before first use) ---'
helpers_start = content.find("helpers = '''", content.find(start_marker))
if helpers_start == -1:
    print("ERROR: helpers = ''' not found")
    exit(1)

end_pos = content.find("'''", helpers_start + len("helpers = '''"))
if end_pos == -1:
    print("ERROR: closing ''' not found")
    exit(1)

end_block = content.find("# Insert helpers before first inline function", end_pos)
if end_block == -1:
    print("ERROR: insert_pos marker not found")
    exit(1)

# Replace the helpers section
new_content = content[:helpers_start] + "helpers = '''\\n" + canonical_helpers + "\\n'''" + content[end_block:]

with open('tools/gen_metal.py', 'w') as f:
    f.write(new_content)

print("gen_metal.py helpers section replaced successfully")