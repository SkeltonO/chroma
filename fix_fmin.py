p = 'tools/gen_metal.py'
c = open(p).read()

# Add fmin, fmax to the std:: replacement loop
c = c.replace(
    "for fn in ['exp', 'log', 'log2', 'exp2', 'pow', 'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'sinh', 'cosh', 'tanh', 'floor', 'ceil', 'fabs', 'fmod', 'max', 'min', 'clamp', 'abs']:",
    "for fn in ['exp', 'log', 'log2', 'exp2', 'pow', 'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2', 'sinh', 'cosh', 'tanh', 'floor', 'ceil', 'fabs', 'fmod', 'max', 'min', 'clamp', 'abs', 'fmin', 'fmax']:"
)

# Also replace std::fminf and std::fmaxf explicitly
c = c.replace("code = code.replace(f'std::{fn}', fn)\n    code = code.replace(f'precise::{fn}', fn)", 
              "code = code.replace(f'std::{fn}', fn)\n    code = code.replace(f'precise::{fn}', fn)")
# Add after the loop
c = c.replace(
    "code = code.replace(f'precise::{fn}', fn)\n\n# Fix fminf/fmaxf",
    "code = code.replace(f'precise::{fn}', fn)\n# Fix std::fminf/std::fmaxf\ncode = code.replace('std::fminf', 'fmin').replace('std::fmaxf', 'fmax')\ncode = code.replace('precise::fminf', 'fmin').replace('precise::fmaxf', 'fmax')\n\n# Fix fminf/fmaxf"
)

open(p, 'w').write(c)
print('fixed fminf/fmaxf')
