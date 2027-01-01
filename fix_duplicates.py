#!/usr/bin/env python3
"""
Fix duplicate struct definitions and exp2f -> exp2 in gen_metal.py
"""
import re

with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# 1. Fix exp2f -> exp2
content = content.replace('exp2f(', 'exp2(')

# 2. Remove duplicate struct definitions that appear after the initial structs block
# The initial structs are at lines 60-120 (TransferControls, DyeTransferParams, DyeTransferConstants, ThreeStripParams)
# Duplicates are at lines ~192, 213, 373, 511, 710

# Find the helpers section start
helpers_start = content.find("helpers = '''")
if helpers_start == -1:
    print("ERROR: helpers section not found")
    exit(1)

# Find the end of the helpers string
end_helpers = content.find("'''", content.find("helpers = '''") + len("helpers = '''"))
if end_helpers == -1:
    print("ERROR: closing ''' not found")
    exit(1)

# Extract the helpers section
helpers_section = content[helpers_start:end_helpers + 3]

# Remove duplicate struct definitions from helpers section
# Keep only the first occurrence of each struct
structs_to_dedup = ['TransferControls', 'DyeTransferParams', 'DyeTransferConstants', 'ThreeStripParams']

for struct_name in structs_to_dedup:
    # Find all occurrences in helpers section
    pattern = rf'struct {struct_name} \{{'
    matches = list(re.finditer(pattern, helpers_section))
    if len(matches) > 1:
        # Remove all but the first occurrence
        for match in reversed(matches[1:]):
            start = match.start()
            # Find the end of this struct (matching closing brace)
            brace_count = 0
            end_pos = match.start()
            for i in range(match.start(), len(helpers_section)):
                if helpers_section[i] == '{':
                    brace_count += 1
                elif helpers_section[i] == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_pos = i + 1
                        break
            # Remove this duplicate struct
            helpers_section = helpers_section[:match.start()] + helpers_section[end_pos:]
            print(f"Removed duplicate {struct_name} at position {match.start()}")

# Replace the helpers section in the content
new_content = content[:content.find("helpers = '''")] + helpers_section + content[end_helpers + 3:]

# Also fix any remaining exp2f -> exp2 in the whole file
new_content = new_content.replace('exp2f(', 'exp2(')

with open('tools/gen_metal.py', 'w') as f:
    f.write(new_content)

print("Fixed duplicates and exp2f")