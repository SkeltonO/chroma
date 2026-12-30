"""Round-trip actual split presets through the headless native OFX suites."""

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from tools import sync_split_calibration as tool


ROOT = Path(__file__).resolve().parents[1]


class SplitCalibration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT / "build").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "build")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        src = ROOT / "ofx/src"
        # Capture the mock host's actual v2 exports, then ask the same native
        # loader to validate and re-save any converted Print preset.
        mock = (src / "test_presets.h").read_text()
        marker = "        auto saved=fields;"
        assert mock.count(marker) == 1
        mock = mock.replace(marker, marker + r'''
        if (i==5 || i==6) {
            namespace fs = std::filesystem;
            auto dir = fs::path(std::getenv("SPLIT_TEST_DIR"));
            fs::copy_file(file,dir/(std::to_string(i)+".flpreset"),fs::copy_options::overwrite_existing);
            if (i==6 && fs::exists(dir/"output.flpreset")) {
                assert(filmlab_presets::transfer((dir/"output.flpreset").string(),6,false,nullptr));
                assert(filmlab_presets::transfer((dir/"reload.flpreset").string(),6,true,nullptr));
                fields=saved;
            }
        }
''')
        source = (src / "test_controls.cpp").read_text().replace('#include "test_presets.h"', mock)
        cls.exe = cls.root / "preset_host"
        subprocess.run(["c++", "-std=c++17", "-I", str(src), "-I", str(ROOT / "ofx/include"),
                        "-x", "c++", "-", "-o", str(cls.exe)], input=source, text=True, check=True)
        cls.run_host()
        cls.native_neg = (cls.root / "5.flpreset").read_text()
        cls.native_print = (cls.root / "6.flpreset").read_text()

    @classmethod
    def run_host(cls):
        subprocess.run([cls.exe], cwd=ROOT, check=True,
                       env={**os.environ, "SPLIT_TEST_DIR": str(cls.root)})

    def setUp(self):
        self.neg = self.root / "negative.flpreset"
        self.prt = self.root / "print.flpreset"
        self.out = self.root / "output.flpreset"
        self.write_inputs()

    def write_inputs(self):
        self.out.unlink(missing_ok=True)
        negative = re.sub(r"negativeStock i [0-9]+", "negativeStock i 2", self.native_neg)
        positive = re.sub(r"printStock i [0-9]+", "printStock i 1", self.native_print)
        for field, (low, _) in tool.CALIBRATION.items():
            positive = re.sub(rf"^{field} d .*", f"{field} d {low:.17g}", positive, flags=re.M)
        self.neg.write_text(negative
                            .replace("push d 3", "push d 0.75").replace("contrast d 2", "contrast d 1.2")
                            .replace("digitalNegativeSpace i 1", "digitalNegativeSpace i 0"))
        self.prt.write_text(positive
                            .replace("FL1 0.1 0.2", 'FL2 escaped \\"text\\" \\\\ path\nsecond line'))

    def test_native_roundtrip(self):
        neg = tool.read_preset(self.neg, 5)
        original = tool.read_preset(self.prt, 6)
        tool.sync(self.neg, self.prt, self.out)
        self.run_host()
        result = tool.read_preset(self.root / "reload.flpreset", 6)
        self.assertEqual(result["negativeStock"], ("i", "2"))
        self.assertEqual(result["printStock"], ("i", "1"))
        self.assertEqual(result["push"], ("d", "0.75"))
        self.assertEqual(result["digitalNegativeSpace"], ("i", "0"))
        self.assertEqual(len(tool.CALIBRATION), 16)
        for key in tool.TRANSFER:
            self.assertNotEqual(original[key], neg[key], key)
        for key, value in original.items():
            self.assertEqual(result[key], neg[key] if key in tool.TRANSFER else value, key)

    def test_process_sync_with_legacy_print(self):
        self.prt.write_text(re.sub(r"^(splitTransferMode|transferDensity|transferChroma) .*\n",
                                   "", self.prt.read_text(), flags=re.M))
        tool.sync(self.neg, self.prt, self.out)
        self.run_host()
        result = tool.read_preset(self.root / "reload.flpreset", 6)
        self.assertEqual(result["splitTransferMode"], ("i", "2"))
        self.assertEqual(result["transferDensity"], ("d", "0"))
        self.assertEqual(result["transferChroma"], ("d", "1"))

    def test_versions_follow_negative(self):
        for legacy in (self.neg, self.prt):
            self.write_inputs()
            legacy.write_text(legacy.read_text().replace("CHROMAPreset2", "CHROMAPreset1")
                              .replace("naturalV1 i 1\n", ""))
            tool.sync(self.neg, self.prt, self.out)
            self.run_host()
            result = tool.read_preset(self.root / "reload.flpreset", 6)
            self.assertEqual("naturalV1" in result, legacy == self.prt)

    def test_no_overwrite(self):
        self.out.write_bytes(b"existing")
        for path in (self.neg, self.prt, self.out):
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                tool.sync(self.neg, self.prt, path)
            self.assertEqual(path.read_bytes(), original)

    def test_reject_invalid(self):
        original = self.neg.read_text()
        fixed = tool.NEGATIVES.index(next(iter(tool.stocks.STILLS)))
        for old, new in (("CHROMAPreset2 5", "CHROMAPreset3 5"),
                         ("CHROMAPreset2 5", "CHROMAPreset2 6"),
                         ("splitTransferMode i 2", "splitTransferMode i 3"),
                         ("recordTrimB d 2\n", ""), ("recordTrimG d 2", "recordTrimG d 3"),
                         ("push d 0.75", "push d nan"), ("push d 0.75", "push d 4"),
                         ("push d 0.75", "push d 1\npush d 2"),
                         ("push d 0.75", "push i 1"), ("push d 0.75\n", ""),
                         ("negativeStock i 2", f"negativeStock i {fixed}")):
            with self.subTest(replacement=new):
                self.neg.write_text(original.replace(old, new))
                with self.assertRaises(ValueError):
                    tool.sync(self.neg, self.prt, self.out)
                self.assertFalse(self.out.exists())
