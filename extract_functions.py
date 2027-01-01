#!/usr/bin/env python3
"""
Extract only function implementations from canonical_helpers_fixed.metal,
skipping all struct definitions and constant array definitions.
"""

with open('canonical_helpers_fixed.metal', 'r') as f:
    content = f.read()

lines = content.split('\n')
filtered = []
skip = None
brace_count = 0

for line in content.split('\n'):
    stripped = line.strip()
    
    # Detect struct definition start
    if stripped.startswith('struct ') and '{' in line:
        skip = 'struct'
        brace_count = 0
        continue
    
    # Detect constant array definitions
    if stripped.startswith('constant float ') and '[' in line and ']' in line and '=' in line:
        skip = 'const_array'
        continue
    
    if skip == 'struct':
        # Count braces to find end of struct
        for ch in line:
            if ch == '{':
                brace_count += 1
            elif ch == '}':
                brace_count -= 1
                if brace_count == 0:
                    skip = None
        continue
    
    if skip == 'const_array':
        if stripped.endswith('};'):
            skip = None
        continue
    
    if not skip:
        # Also fix exp2f -> exp2, fmaxf -> fmax
        line = line.replace('exp2f(', 'exp2(').replace('fmaxf(', 'fmax(')
        print(line)