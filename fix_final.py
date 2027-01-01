#!/usr/bin/env python3
"""
Final fixes for gen_metal.py:
1. Replace fmaxf with fmax
2. Remove duplicate struct definitions
3. Fix exp2f -> exp2
"""
import re

with open('tools/gen_metal.py', 'r') as f:
    content = f.read()

# 1. Fix fmaxf -> fmax
content = content.replace('fmaxf(', 'fmax(')

# 2. Fix exp2f -> exp2
content = content.replace('exp2f(', 'exp2(')

# 3. Remove duplicate struct definitions from helpers section
helpers_start = content.find("helpers = '''")
if helpers_start == -1:
    print("ERROR: helpers section not found")
    exit(1)

end_helpers = content.find("'''", content.find("helpers = '''") + len("helpers = '''"))
if end_helpers == -1:
    print("ERROR: closing ''' not found")
    exit(1)

helpers_section = content[helpers_start:end_helpers + 3]

# Remove duplicate struct definitions - keep only first occurrence
structs_to_dedup = ['TransferControls', 'DyeTransferParams', 'DyeTransferConstants', 'DyeTransferConstantsDye', 'ThreeStripParams']

for struct_name in structs_to_dedup:
    pattern = rf'struct {struct_name} \{{'
    matches = list(re.finditer(rf'struct {struct_name} \{{', helpers_section))
    if len(matches) > 1:
        for match in reversed(matches[1:]):
            start = match.start()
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
            helpers_section = helpers_section[:match.start()] + helpers_section[end_pos:]
            print(f"Removed duplicate {struct_name}")

# Also fix exp2f -> exp2 and fmaxf -> fmax in helpers
helpers_section = helpers_section.replace('exp2f(', 'exp2(')
helpers_section = helpers_section.replace('fmaxf(', 'fmax(')

# Replace the helpers section
helpers_start_pos = content.find("helpers = '''")
end_helpers_pos = content.find("'''", content.find("helpers = '''") + len("helpers = '''"))
end_block = content.find("# Insert helpers before first inline function", end_helpers_pos)

new_content = content[:helpers_start] + "helpers = '''\\n" + helpers_section + "\\n'''" + content[end_block:]

# Also fix any remaining fmaxf/exp2f in the rest of the file
new_content = new_content.replace('fmaxf(', 'fmax(').replace('exp2f(', 'exp2(')

with open('tools/gen_metal.py', 'w') as f:
    f.write(new_content)

print("Fixed all issues")