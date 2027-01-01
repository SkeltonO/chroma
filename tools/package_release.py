"""Package previously built macOS, Linux and Windows OFX artifacts."""
from hashlib import sha256
import subprocess
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED
from filmlab import __version__, dctl, export_lut, look
from tools.gen_dns_bridge import generate

root = Path(f'CHROMA-v{__version__}')
out = Path('build/releases') / root
out.mkdir(parents=True, exist_ok=True)
subprocess.run(["/bin/sh", "packaging/build-panel.sh"], check=True)
checksums = []
for platform, folder in [('macOS-universal', 'ofx'), ('Windows-x64', 'cross/Win64'),
                         ('Linux-x86_64', 'cross/Linux-x86-64')]:
    base = Path(os.environ.get('CHROMA_CROSS_DIR', 'build/cross')) / Path(folder).name if folder.startswith('cross/') else Path('build') / folder
    bundle = base / 'FilmLab.ofx.bundle'
    binary, = bundle.glob('Contents/*/FilmLab.ofx')
    if __version__.encode() not in binary.read_bytes():
        raise ValueError(f'Stale binary in {folder}')
    archive = out / f'{root}-{platform}.zip'
    files = [Path('README.md'), Path('CHANGELOG.md'), Path('LICENSE'),
             Path('NOTICE'), Path('ofx/LICENSE.md'), Path('SECURITY.md'), Path('docs/FilmLab-Guide.pdf'),
             Path('docs/colour-science.md'), Path('docs/digital-negative-space.md'), Path('docs/reference-controls.md'),
             *(Path('docs') / f'{name}.md' for name in (
                 'COLOUR_MANAGEMENT_CONTRACT', 'COMPANION_DCTLS', 'DNS_GRADING_BRIDGE',
                 'FNWS_SPECIFICATION', 'IMAGE_FORMATION_ARCHITECTURE', 'MIGRATION_GUIDE',
                 'NATURAL_EXTRACTION', 'RESOLVE_VALIDATION_GUIDE', 'STOCK_PROVENANCE_REPORT')),
             Path('install.sh'), Path('install.ps1'), Path('install.cmd')]
    files.extend([Path('docs/Factory-Looks.md'), Path('docs/Resolve-Stage-Setup.md')])
    with ZipFile(archive, 'w', ZIP_DEFLATED) as z:
        z.write('docs/SPLIT_CALIBRATION.md', root / 'docs/SPLIT_CALIBRATION.md')
        z.write('tools/sync_split_calibration.py', root / 'tools/sync_split_calibration.py')
        z.write('powergrades/docs/collections.md', root / 'docs/powergrades/docs/collections.md')
        z.write('powergrades/docs/workflows.md', root / 'docs/powergrades/docs/workflows.md')
        z.write('factory/looks.json', root / 'docs/factory/looks.json')
        for group in ('architectures', 'production', 'manifests', 'pipeline-profiles'):
            for recipe in sorted((Path('powergrades') / group).glob('*.json')):
                z.write(recipe, root / 'docs' / recipe)
        for f in files + sorted(Path('dctl').glob('*.dctl')):
            z.write(f, root / f)
        if platform.startswith('macOS'):
            z.write('tools/sync_resolve_dctls.py', root / 'Tools/sync_resolve_dctls.py')
            z.write('build/FilmLabWindow', root / 'Tools/FilmLabWindow')
        if platform.startswith('Windows'):
            z.write('ofx/LICENSE.md', root / 'Tools/OpenFX-LICENSE.md')
        z.write("preview.png", root / "Tools/preview.png")
        z.write('packaging/Install CHROMA.command', root / 'Install CHROMA.command')
        launcher = 'CHROMA Panel.cmd' if platform.startswith('Windows') else 'CHROMA Panel.command'
        z.write(Path('packaging') / launcher, root / 'Tools' / launcher)
        for f in sorted(Path('filmlab').glob('*.py')) + sorted(Path('presets').glob('*.json')):
            z.write(f, root / 'Tools' / f)
        for name in ('__init__.py', 'ElementTree.py', 'common.py', 'LICENSE'):
            f = Path('filmlab/_defusedxml') / name
            z.write(f, root / 'Tools' / f)
        for f in bundle.rglob('*'):
            if f.is_file() and f.name in ('FilmLab.ofx', 'Info.plist', 'CodeResources'):
                z.write(f, root / f.relative_to(bundle.parent))
    with ZipFile(archive) as z:
        assert z.testzip() is None
        names = z.namelist()
        expected = sorted(str(root / f) for f in Path('dctl').glob('*.dctl'))
        assert expected and sorted(n for n in names if n.endswith('.dctl')) == expected
        assert len([n for n in names if '/powergrades/production/' in n]) == 12
        assert f'{root}/docs/factory/looks.json' in names
        assert not any('/drx/' in n or '/research/' in n or '/private-photo/' in n for n in names)
        for script in ('install.sh', 'install.ps1', 'install.cmd'):
            assert f'{root}/{script}' in names, script
    checksums.append(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n')
# Keep optional examples outside the legacy installer catalogue.
with TemporaryDirectory(dir='build') as folder:
    extras = Path(folder)
    key = 'vision3_500t@kodak_2383'
    doc = look.from_stock(key, name='Natural v1 - 500T / 2383')
    doc['rendering'] = 'natural-v1'
    for stage in ('negative', 'print'):
        for effect in ('grain', 'halation'):
            doc['textures'][stage][effect]['enabled'] = False
    look.save(doc, extras / 'Natural-v1.json')
    (extras / 'Natural-v1.dctl').write_text(dctl.build_preset(doc))
    for size in (33, 65):
        export_lut.to_cube(key, extras / f'Natural-{size}.cube', size, doc, resolve=True)
    generate(extras)
    archive = out / f'{root}-Natural-extras.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED) as z:
        for f in sorted(extras.iterdir()):
            z.write(f, root / f.name)
        for f in ('LICENSE', 'NOTICE', 'docs/DNS_GRADING_BRIDGE.md', 'docs/NATURAL_EXTRAS.md'):
            z.write(f, root / Path(f).name)
    with ZipFile(archive) as z:
        assert z.testzip() is None
    checksums.append(f'{sha256(archive.read_bytes()).hexdigest()}  {archive.name}\n')
(out / 'SHA256SUMS.txt').write_text(''.join(checksums))
