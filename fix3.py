import re
p = 'tools/gen_metal.py'
c = open(p).read()
old = '''    # Also fix the function calls to pass &ctrl
    render_pixel_code = re.sub(
        r'dyeTransfer\(lin, p\.processingMode==kDyeIII, p\.contrast,\s*exp2\(p\.recordTrim\[0\]\),\s*exp2\(p\.recordTrim\[1\]\),\s*exp2\(p\.recordTrim\[2\]\),\s*ctrl\);',
        'dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), &ctrl);',
        render_pixel_code
    )'''
new = '''    # Also fix the function calls to pass &ctrl
    render_pixel_code = re.sub(
        r'dyeTransfer\(lin, p\.processingMode==kDyeIII, p\.contrast,\s*exp2\(p\.recordTrim\[0\]\),\s*exp2\(p\.recordTrim\[1\]\),\s*exp2\(p\.recordTrim\[2\]\),\s*ctrl\);',
        'dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast, exp2(p.recordTrim[0]), exp2(p.recordTrim[1]), exp2(p.recordTrim[2]), &ctrl);',
        render_pixel_code
    )
    # Fix printRecords call in dye transfer block (no ctrl passed) - create default TransferControls
    render_pixel_code = re.sub(
        r'printRecords\(lin,p\.splitTransferMode==kDyeIII\);',
        'TransferControls ctrl2 = {}; ctrl2.recordSeparation = 0.0f; ctrl2.recordContrast[0] = ctrl2.recordContrast[1] = ctrl2.recordContrast[2] = 1.0f; ctrl2.dyePurity = 0.0f; ctrl2.densitySaturation = 0.0f; ctrl2.shadowSeparation = 0.0f; ctrl2.highlightCompression = 0.0f; ctrl2.neutralLock = 0.0f; ctrl2.printDensityTrim[0] = ctrl2.printDensityTrim[1] = ctrl2.printDensityTrim[2] = 0.0f; ctrl2.gamutContain = 0.0f; printRecords(lin, p.splitTransferMode==kDyeIII, &ctrl2);',
        render_pixel_code
    )'''
c = c.replace(old, new)
open(p, 'w').write(c)
print('fix 3 done')
