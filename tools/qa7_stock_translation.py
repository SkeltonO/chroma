"""Translate legacy scene-linear stock settings without changing the OFX engine."""
import argparse
import math
from pathlib import Path
import re


def translate(text):
    fields = {}
    for name, value in re.findall(r'^(\w+) [id] (.+)$', text, re.MULTILINE):
        if name in fields:
            raise ValueError(f'Duplicate field {name}')
        fields[name] = value
    if fields['processingMode'] in ('4', '5'):
        return text  # Technicolor uses a separate process model.
    if fields['linearInput'] != '1' or fields['outputEncoding'] != '1':
        raise ValueError('Expected scene-linear input and output')
    if float(fields['grainColour']) != .35 or float(fields['grainSize']) != .8:
        raise ValueError('Unexpected legacy grain model')
    # The DCTL mixes common and channel noise directly. OFX normalizes its RMS.
    grain = float(fields['grainAmount'])
    if not 0 <= grain <= 1:
        raise ValueError('Invalid grain amount')
    amount = grain * math.sqrt(.65 ** 2 + .35 ** 2)
    text = re.sub(r'^grainAmount d .+$', f'grainAmount d {amount:.12g}', text, flags=re.M)
    if any(float(fields['printer' + c]) for c in 'RGB'):
        # The legacy printer adds stops directly, without soft lamp spill.
        text, count = re.subn(r'^ceilingSoftness d .+$', 'ceilingSoftness d 0', text, flags=re.M)
        if count != 1:
            raise ValueError('Missing lamp control')
    return text


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('legacy', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    files = sorted(args.legacy.glob('*.flpreset'))
    if not files or args.output.resolve() == args.legacy.resolve():
        parser.error('Use a populated legacy directory and a separate output directory')
    converted = {f.name: translate(f.read_text()) for f in files}
    args.output.mkdir(parents=True, exist_ok=False)
    for name, text in converted.items():
        (args.output / name).write_text(text)
