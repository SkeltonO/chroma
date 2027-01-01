import sys
sys.path.insert(0, 'tools')
from visual_transfer_regression import test_patches, analyze
patches = test_patches()
print('Running analyze...')
results, images = analyze(patches)
print(f'Results: {len(results)}')
print(f'Images: {list(images.keys())}')
