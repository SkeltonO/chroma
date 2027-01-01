import sys
sys.path.insert(0, 'tools')
from visual_transfer_regression import test_patches, transfer_array, chart_image
import numpy as np

patches = test_patches()
chart = chart_image(patches)
print(f'Chart shape: {chart.shape}')

# Test a single process/setting/path
print('Testing Process III, default, combined...')
out, dye, trans = transfer_array(chart, True, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0)
print(f'Out shape: {out.shape}, min: {out.min()}, max: {out.max()}')

print('Testing Process IV, default, combined...')
out, dye, trans = transfer_array(chart, False, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0)
print(f'Out shape: {out.shape}, min: {out.min()}, max: {out.max()}')

print('All basic tests passed!')
