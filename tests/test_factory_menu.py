"""The native OFX menu persists choice indices, including the first sixteen recipes."""
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]


class FactoryMenuTests(unittest.TestCase):
    def test_append_only_menu(self):
        looks = json.loads((ROOT/'factory/looks.json').read_text())['looks']
        self.assertEqual([look['name'] for look in looks[:34]], [
            'Arc Light', 'Summer Reel', 'Glass Station', 'Open Window',
            'Dye Theatre', 'Retained Silver', 'Silk Paper', 'Flash Red',
            'Sunday Album', 'North Portrait', 'Wire Service', 'Pearl Grey',
            'Oxide', 'Blue Hour', 'Clean Day', 'Quiet Night',
            'Neutral Cinema', 'White Sweep', 'Field Notes', 'Concrete and Glass',
            'Side Light', 'Linen', 'Noon Exterior', 'Amber Interior',
            'Last Train', 'Pastel Print', 'Slide Projector', 'Archive Print',
            'Dense Red', 'Silver Screen', 'Pocket Camera', 'Cold Silver',
            'Technicolor Process III', 'Technicolor Process IV',
        ])
        self.assertEqual(len({look['id'] for look in looks}), len(looks))

    def test_native_recipes_agree_with_manifest(self):
        looks = json.loads((ROOT/'factory/looks.json').read_text())['looks']
        rows = (ROOT/'ofx/src/factory_rows.inc').read_text().splitlines()
        presets = sorted((ROOT/'presets').glob('*.json'))
        keys = 'contrast saturation grain halation diffusion bleach warmth shoulder shadows density'.split()
        self.assertEqual(len(rows), len(looks))
        for row, look in zip(rows, looks):
            with self.subTest(look=look['name']):
                title, index, *values = json.loads('['+row.strip()[1:-2]+']')
                self.assertEqual(title, look['category']+' / '+look['name'])
                self.assertGreater(index, 0)
                preset = presets[index-1]
                self.assertEqual(preset.stem, look['dependencies']['preset'])
                self.assertEqual(json.loads(preset.read_text())['stock'], look['dependencies']['stock'])
                if 'processingMode' in look['dependencies']:
                    self.assertEqual(values.pop(), look['dependencies']['processingMode'])
                self.assertEqual(values, [look['parameters'][k] for k in keys])
                self.assertTrue(look['workflow'].strip())
                if look['mono']:
                    self.assertEqual(look['parameters']['saturation'], 0)
