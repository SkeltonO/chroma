"""Index candidate control names in locally installed macOS OFX descriptions.

This uses bounded sets of adjacent identifier strings. No plugin is loaded.
Review spans after a vendor upgrade. No shaders, hint text or assets are exported.
"""
import csv
import hashlib
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PLUGINS = Path('/Library/OFX/Plugins')
SPANS = {
    'PhotoChemist3Beta': [
        ('input_mode', 'tex_mtf_sync'),
        ('math_version', 'math_version'),
        ('open_textures_editor', 'open_textures_editor_mtf'),
        ('print_global_gamma_offset', 'print_global_dmax_offset'),
        ('proc_spec_strength', 'proc_spec_meta_mix'),
        ('save_as_preset', 'factory_current_default'),
    ],
    'Genesis': [('input_colorspace', 'export_lut_65')],
    'Contour': [('general_workingSpace', 'curve_showCurve')],
    'spektrafilm': [('colorGroup', 'tetraYellowLuminance')],
}


def inventory(name, spans):
    binary = PLUGINS / f'{name}.ofx.bundle/Contents/MacOS/{name}.ofx'
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    lines = subprocess.check_output(
        ['strings', '-arch', 'arm64', str(binary)], text=True, errors='replace'
    ).splitlines()
    seen = set()
    for first, last in spans:
        start = lines.index(first)
        end = lines.index(last, start)
        if end - start > 1600:
            raise ValueError(f'Review changed descriptor range for {name}: {first}')
        for index in range(start, end + 1):
            key = lines[index]
            if not re.fullmatch(r'[a-z][a-zA-Z0-9_]+', key) or key in seen:
                continue
            if key.endswith(('Group', '_group', '_openLicense', '_help')):
                continue
            seen.add(key)
            kind = 'candidate'
            if key.startswith(('fse_', 'raw_', 'factory_', 'preset_manager_')) or key in {
                'photochemist_was_initialized', 'preset_selection_keys'}:
                kind = 'state or management'
            yield name, key, kind, index + 1, digest


def main():
    target = ROOT / 'build/reference-controls.csv'
    rows = []
    for name, spans in SPANS.items():
        if not (PLUGINS / f'{name}.ofx.bundle').exists():
            print(f'{name} missing')
            continue
        group = list(inventory(name, spans))
        print(name, len(group), group[0][-1][:12])
        rows.extend(group)
    target.parent.mkdir(exist_ok=True)
    with target.open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['bundle', 'identifier', 'classification', 'arm64_string_line', 'sha256'])
        writer.writerows(rows)


if __name__ == '__main__':
    main()
