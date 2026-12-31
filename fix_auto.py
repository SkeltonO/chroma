import re
p = 'tools/gen_metal.py'
c = open(p).read()

# Fix auto keyword - replace with explicit type for known patterns
# auto c = buildDyeTransferConstants -> DyeTransferConstants c = buildDyeTransferConstants
c = c.replace('auto c = buildDyeTransferConstants', 'DyeTransferConstants c = buildDyeTransferConstants')

# Also fix any other auto usages
c = re.sub(r'\bauto\s+(\w+)\s*=', r'float \1 =', c)

open(p, 'w').write(c)
print('fixed auto')
