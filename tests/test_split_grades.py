"""Check shipped snapshots against native generation and CPU split processing."""
from pathlib import Path
import tempfile
import unittest

from tools.split_grades import ROOT, DEST, LOOKS, author
from tools.sync_split_calibration import TRANSFER, read_preset


class SplitGrades(unittest.TestCase):
    def test_pairs(self):
        (ROOT / "build").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "build") as temp:
            folder = Path(temp)
            author(folder)
            self.assertEqual(len(list(folder.glob("*.flpreset"))), 28)
            for path in [folder / "looks.json", *folder.glob("*.flpreset")]:
                self.assertEqual(path.read_bytes(), (DEST / path.name).read_bytes(), path.name)
            frames = set()
            for key, *_ in LOOKS:
                neg = read_preset(folder / f"{key}-Negative.flpreset", 5)
                prt = read_preset(folder / f"{key}-Print.flpreset", 6)
                for field in (*TRANSFER, "printStock", "naturalV1"):
                    self.assertEqual(neg[field], prt[field], (key, field))
                self.assertEqual(neg["linearInput"], ("i", "5"))
                self.assertEqual(prt["outputEncoding"], ("i", "4"))
                frames.add((folder / f"{key}.rgb").read_bytes())
            self.assertEqual(len(frames), 14)
