p = 'tools/gen_metal.py'
c = open(p).read()

# The namespace prefix removal happens early but some usages in renderPixel 
# might not be caught because they're in the code section that gets processed later.
# Let's add more aggressive namespace removal after all code is assembled.

# Add after the main namespace removal section
old = """code = code.replace('dye_transfer::renderThreeStrip', 'renderThreeStrip')

# Remove chroma:: from variable declarations"""
new = """code = code.replace('dye_transfer::renderThreeStrip', 'renderThreeStrip')

# Additional namespace removal for any missed cases
code = code.replace('chroma::', '')
code = code.replace('dye_transfer::', '')

# Remove chroma:: from variable declarations"""
c = c.replace(old, new)

open(p, 'w').write(c)
print('fixed namespace prefixes')
