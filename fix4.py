p = 'tools/gen_metal.py'
c = open(p).read()
# Fix stubs - add thread to all pointer params in dyeTransferPixel and renderThreeStrip
c = c.replace(
    'inline void dyeTransferPixel(thread float *rgb, thread float *out, float exposure, thread DyeTransferConstants *c) {',
    'inline void dyeTransferPixel(thread float *rgb, thread float *out, float exposure, thread DyeTransferConstants *c) {'
)
c = c.replace(
    'inline void renderThreeStrip(thread ThreeStripParams *tp, float r, float g, float b, int x, int y, thread float *out) {',
    'inline void renderThreeStrip(thread ThreeStripParams *tp, float r, float g, float b, int x, int y, thread float *out) {'
)
open(p, 'w').write(c)
print('fix 4 done')
