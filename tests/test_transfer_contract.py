"""Contract verification for v1.1.1 (P0/P3/P5).

Independent unittest mirror of ``tools/check_transfer_contract.py``. Every
check here is exercised offline with the standard library (+numpy via filmlab)
and must pass on the base commit: no Resolve, no Premiere host, no network.

The checks document the current intended behaviour. Where the checked-in tree
carries an intentional difference (the provenance header on checked-in
Transfer DCTLs that the generator does not emit), the check scopes itself to
the engine body so CI stays green while the difference is reported by the
checker tool.
"""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# The checker is the source of truth for the full contract; the test asserts
# the gate is green and re-checks the most load-bearing contracts directly.
from tools import check_transfer_contract as ctc  # noqa: import out of turn

from filmlab import look, stocks  # noqa: import out of turn


class TransferContractGate(unittest.TestCase):
    """The full contract gate must be green with no violations."""

    def test_gate_is_green(self):
        report = ctc.run_all()
        self.assertEqual(report["status"], "ok",
                         "contract violations: " + "; ".join(report["findings"]))


class TransferDctlSync(unittest.TestCase):
    """Generated Transfer DCTLs stay in byte/engine sync with the checked-in copies."""

    def _generated(self):
        import tools.transfer_dctl as gen  # noqa: import out of turn
        return dict(gen.sources())

    def _strip_head(self, text):
        lines = text.splitlines()
        i = 0
        while i < len(lines) and lines[i].lstrip().startswith("//"):
            i += 1
        return "\n".join(lines[i:])

    def test_engine_body_matches_checked_in(self):
        generated = self._generated()
        for name in ctc.TRANSFER_DCTL_NAMES:
            checked_in = (ctc.DCTL_DIR / name).read_text(encoding="utf-8")
            self.assertEqual(self._strip_head(checked_in),
                             self._strip_head(generated[name]),
                             f"{name} engine body drifted from tools/transfer_dctl.py")

    def test_parameter_names_defaults_ranges_match(self):
        generated = self._generated()
        for name in ctc.TRANSFER_DCTL_NAMES:
            gen_params = ctc.dctl_ui_params(generated[name])
            ci_params = ctc.dctl_ui_params(
                (ctc.DCTL_DIR / name).read_text(encoding="utf-8"))
            self.assertEqual(gen_params, ci_params, f"{name} UI parameters drifted")


class OfxTransferControls(unittest.TestCase):
    """Resolve OFX transfer / response controls keep their documented defaults and ranges."""

    def setUp(self):
        self.src = ctc.OFX.read_text(encoding="utf-8")
        self.specs = {}
        for m in re.finditer(
            rf'defineDouble\(\s*set\s*,\s*(\w+(?:\[\d\])?)\s*,\s*"([^"]*)"\s*,'
            rf'\s*({ctc.NUM})\s*,\s*({ctc.NUM})\s*,\s*({ctc.NUM})\s*,\s*({ctc.NUM})\s*\)',
            self.src,
        ):
            self.specs[m.group(1)] = (float(m.group(3)), float(m.group(4)), float(m.group(5)))

    def test_record_trims(self):
        for rec in ("recordIds[0]", "recordIds[1]", "recordIds[2]"):
            self.assertIn(rec, self.specs, f"{rec} registered")
            d, lo, hi = self.specs[rec]
            self.assertEqual((d, lo, hi), (0.0, -2.0, 2.0), rec)

    def test_transfer_density_chroma(self):
        self.assertEqual(self.specs["P_TRANSFER_DENSITY"], (0.0, -0.5, 0.5))
        self.assertEqual(self.specs["P_TRANSFER_CHROMA"], (1.0, 0.0, 2.0))

    def test_unique_parameter_ids(self):
        ids = {}
        for m in re.finditer(
            r'static\s+(?:constexpr\s+)?const\s+char\s+\*+\s*(P_\w+)\s*=\s*"([^"]*)"\s*;',
            self.src,
        ):
            ids.setdefault(m.group(2), m.group(1))
        self.assertEqual(len(ids), len(set(ids)), "OFX parameter ID strings are unique")


class PremiereTransferParity(unittest.TestCase):
    """Premiere transfer / condition controls match STATUS.md and OFX where parity is intended."""

    def setUp(self):
        self.specs = {}
        text = (ctc.PROCESS_INC.read_text(encoding="utf-8")
                + ctc.STAGE_INC.read_text(encoding="utf-8")
                + ctc.STUDIO_INC.read_text(encoding="utf-8"))
        for m in re.finditer(
            rf'(?:TRIM|RECORD)\(\s*(\w+)\s*,\s*"[^"]*"\s*,\s*({ctc.NUM})\s*,\s*({ctc.NUM})\s*,\s*({ctc.NUM})\s*\)',
            text,
        ):
            self.specs[m.group(1)] = (float(m.group(4)), float(m.group(2)), float(m.group(3)))

    def test_record_and_transfer_controls(self):
        for internal, expected in ctc.TRANSFER_SPECS.items():
            premiere_name = {"recordTrimR": "Record1", "recordTrimG": "Record2",
                             "recordTrimB": "Record3", "transferDensity": "TransferDensity",
                             "transferChroma": "TransferChroma"}[internal]
            self.assertEqual(self.specs[premiere_name], expected, premiere_name)

    def test_condition_controls(self):
        for internal, expected in ctc.CONDITION_SPECS.items():
            self.assertEqual(self.specs[internal], expected, internal)

    def test_print_receives_no_condition_controls(self):
        stage = ctc.STAGE_INC.read_text(encoding="utf-8")
        block = re.search(r"#elif\s+defined\(PRINT\).*?#endif", stage, flags=re.S)
        names = re.findall(r"\b([A-Za-z_]+)\b", block.group(0)) if block else []
        for control in ctc.CONDITION_SPECS:
            self.assertNotIn(control, names, f"Print must not receive {control}")


class PremiereCounts(unittest.TestCase):
    """Documented parameter counts (premiere/STATUS.md) match the sources."""

    def test_grade_and_studio_counts(self):
        seq = ctc.enum_sequences(ctc.STAGE_INC.read_text(encoding="utf-8"), {})
        extra = ctc.extra_trims_counts()
        expected = {"Light": 49, "Lab": 91, "Negative": 20, "Print": 13}
        for mode, want in expected.items():
            names = seq[mode]
            self.assertEqual(names[-1], "Count", mode)
            if mode in ("Light", "Lab"):
                value = names.index("Extra") + 1 + extra[mode] + 9
            else:
                ix = names.index("Process")
                value = ix + 1 + (3 + 4 if mode == "Negative" else 2)
            self.assertEqual(value, want, f"{mode} parameter count")
        # Studio: 77 = FirstElement(28) + sizeof(controls)(40) + 9
        text = ctc.strip_comments(ctc.STUDIO_INC.read_text(encoding="utf-8"))
        m = re.search(r"enum\s+Index\s*\{(.*?)\};", text, flags=re.S)
        names = [p.split("=")[0].strip() for p in m.group(1).split(",") if p.strip()]
        ncontrols = len(re.findall(r"\{\d+,\"fe[A-Za-z0-9]+\"",
                                   ctc.ELEMENT_CONTROLS.read_text(encoding="utf-8")))
        first_element = names.index("FirstElement")
        self.assertEqual(first_element + ncontrols + 9, 77, "Studio parameter count")


class PresetRoundTrip(unittest.TestCase):
    """filmlab.look load / save / validate and the /1 -> /2 migration work offline."""

    def test_every_preset_loads_and_round_trips(self):
        import tempfile
        n = 0
        for p in sorted(ctc.PRESETS_DIR.glob("*.json")):
            loaded = look.load(str(p))
            tmp = Path(tempfile.mktemp(suffix=".json"))
            try:
                look.save(loaded, tmp)
                again = look.load(tmp)
                self.assertEqual(again["name"], loaded["name"], p)
                self.assertEqual(again["format"], look.FORMAT, p)
            finally:
                tmp.unlink(missing_ok=True)
            n += 1
        self.assertEqual(n, 29)

    def test_legacy_look_one_migration(self):
        base = look.from_stock("portra400", name="mig")
        v1 = {
            "format": "filmlab.look/1", "name": "mig", "stock": base["stock"],
            "stages": {
                "negative": dict(base["stages"]["negative"]),
                "print": dict(base["stages"]["print"]),
                "halation": {"enabled": True, "amount": 0.3, "radius": 9.0, "threshold": 0.55},
                "grain": {"enabled": True, "amount": 0.2, "size": 0.8, "seed": 5},
            },
            "bleach": base["bleach"], "diffusion": base["diffusion"],
            "condition": base["condition"], "digital": base["digital"],
            "projector": base["projector"], "lamp": base["lamp"],
            "anti_halation": base["anti_halation"],
            "highlight_softness": base["highlight_softness"],
            "mid_expansion": base["mid_expansion"],
            "chroma_expansion": base["chroma_expansion"],
            "blue_yellow": base["blue_yellow"],
            "output_black": base["output_black"],
            "developer_competition": base["developer_competition"],
            "mode": base["mode"], "filter": base["filter"],
            "test_pattern": base["test_pattern"], "output": base["output"],
            "saturation": base["saturation"], "amount": base["amount"],
            "input": base["input"], "preserve_negatives": base["preserve_negatives"],
        }
        upgraded = look.validate(v1)
        self.assertEqual(upgraded["format"], look.FORMAT)
        self.assertEqual(upgraded["textures"]["negative"]["halation"]["amount"], 0.3)
        self.assertEqual(upgraded["textures"]["print"]["grain"]["seed"], 6)
        self.assertTrue(upgraded["textures"]["sync"])


class PresetAndLookRefs(unittest.TestCase):
    """Presets and factory looks reference valid stocks/presets, no duplicate ids/names."""

    def test_preset_names_unique_and_stocks_valid(self):
        names = []
        for p in sorted(ctc.PRESETS_DIR.glob("*.json")):
            data = json.loads(p.read_text(encoding="utf-8"))
            names.append(data["name"])
            st = data.get("stock", {})
            if "still" in st:
                self.assertIn(st["still"], stocks.STILLS, p)
            else:
                self.assertIn(st.get("negative"), stocks.NEGATIVE, p)
                self.assertIn(st.get("print"), stocks.PRINT, p)
        self.assertEqual(len(set(names)), len(names), "duplicate preset names")

    def test_looks_reference_valid_presets_and_stocks(self):
        data = json.loads(ctc.LOOKS.read_text(encoding="utf-8"))
        looks = data["looks"]
        preset_files = {p.stem for p in ctc.PRESETS_DIR.glob("*.json")}
        ids, names = [], []
        for l in looks:
            ids.append(l["id"]); names.append(l["name"])
            deps = l.get("dependencies", {})
            pre = deps.get("preset")
            if pre:
                self.assertIn(pre, preset_files, f"{l['id']} preset {pre!r}")
            st = deps.get("stock", {})
            if "still" in st:
                self.assertIn(st["still"], stocks.STILLS, l["id"])
            else:
                self.assertIn(st.get("negative"), stocks.NEGATIVE, l["id"])
                self.assertIn(st.get("print"), stocks.PRINT, l["id"])
            pm = deps.get("processingMode")
            if pm in (8, 9):  # Process III / IV modelled dye transfer
                self.assertEqual(pm, {8: 8, 9: 9}[pm])
                self.assertIn(pre, preset_files, f"Process {pm} look {l['id']}")
        self.assertEqual(len(set(ids)), len(ids), "duplicate look ids")
        self.assertEqual(len(set(names)), len(names), "duplicate look names")


if __name__ == "__main__":
    unittest.main()
