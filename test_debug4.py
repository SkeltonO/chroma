import sys
sys.path.insert(0, 'tools')
from visual_transfer_regression import build
print('Running build...')
summary, results = build()
print(f'Build complete: {len(results)} results, {summary["runtime_sec"]}s')
