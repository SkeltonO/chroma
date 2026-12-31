import sys
sys.path.insert(0, '.')
from filmlab import stocks
from ofx.src.filmlab_preset_io import names

for i in range(9):
    print(f'Effect {i}: {len(names(i))} params')
    n = names(i)
    if 'colourCompression' in n:
        print(f'  -> has colourCompression')
    if 'naturalV1' in n:
        print(f'  -> has naturalV1')
    if 'naturalShoulder' in n:
        print(f'  -> has naturalShoulder')