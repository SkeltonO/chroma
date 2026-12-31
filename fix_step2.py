import re
p = 'tools/gen_metal.py'
c = open(p).read()

# Fix 3: Add std::fminf, std::fmaxf, std::cbrt replacement
old = """code = code.replace(f'std::{fn}', fn)
    code = code.replace(f'precise::{fn}', fn)

# Fix fminf/fmaxf"""
new = """code = code.replace(f'std::{fn}', fn)
    code = code.replace(f'precise::{fn}', fn)
# Fix std::fminf/std::fmaxf/std::cbrt
code = code.replace('std::fminf', 'fmin').replace('std::fmaxf', 'fmax')
code = code.replace('precise::fminf', 'fmin').replace('precise::fmaxf', 'fmax')
code = code.replace('std::cbrt', 'cbrt').replace('precise::cbrt', 'cbrt')

# Fix fminf/fmaxf"""
c = c.replace(old, new)

# Fix 4: Add cbrt -> pow conversion
old2 = """code = code.replace('fminf(', 'fmin(').replace('fmaxf(', 'fmax(')
code = code.replace('fmin(', 'min(').replace('fmax(', 'max(')

# Fix sqrtf"""
new2 = """code = code.replace('fminf(', 'fmin(').replace('fmaxf(', 'fmax(')
code = code.replace('fmin(', 'min(').replace('fmax(', 'max(')
# Fix cbrt -> pow(x, 1/3)
code = re.sub(r'cbrt\(([^)]+)\)', r'pow(\1, 1.0/3.0)', code)

# Fix sqrtf"""
c = c.replace(old2, new2)

open(p, 'w').write(c)
print('Fix 3,4 done')
