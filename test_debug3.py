import sys
sys.path.insert(0, 'tools')
import numpy as np
from visual_transfer_regression import transfer_array

# Test with a tiny image
tiny = np.ones((10, 10, 3), dtype=np.float64) * 0.18
print(f'Tiny shape: {tiny.shape}')

print('Testing Process III...')
out, dye, trans = transfer_array(tiny, True, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0)
print(f'Out shape: {out.shape}, min: {out.min()}, max: {out.max()}')

print('Testing Process IV...')
out, dye, trans = transfer_array(tiny, False, 1.0, 1.0, 1.0, 1.0, 0.0, 1.0)
print(f'Out shape: {out.shape}, min: {out.min()}, max: {out.max()}')

print('All basic tests passed!')
