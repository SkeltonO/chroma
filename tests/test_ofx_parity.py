"""Compile the OFX core maths and check it against the Python engine.

The plugin cannot be loaded into Resolve from a test, but the maths can be
compared exactly, and that is where a wrong pixel would come from. Any
divergence between ofx/src/filmlab_core.h and filmlab/pipeline.py shows up here.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from filmlab import pipeline, stocks

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "ofx", "src")
SRC_DIR = SRC

PROBES = np.array([
    [0.00, 0.00, 0.00], [0.05, 0.05, 0.05], [0.18, 0.18, 0.18],
    [0.50, 0.50, 0.50], [1.00, 1.00, 1.00], [0.80, 0.20, 0.10],
    [0.10, 0.30, 0.70], [0.35, 0.62, 0.24], [0.92, 0.86, 0.71],
    [0.4623, 0.4623, 0.4623],   # sRGB for scene-linear 0.18, i.e. mid grey
])


def _build_and_run():
    cc = shutil.which("clang++") or shutil.which("c++") or shutil.which("g++")
    if cc is None:
        raise unittest.SkipTest("no C++ compiler available")
    with tempfile.TemporaryDirectory() as d:
        exe = os.path.join(d, "test_core")
        build = subprocess.run(
            [cc, "-std=c++17", "-O2", "-I", SRC, os.path.join(SRC, "test_core.cpp"), "-o", exe],
            capture_output=True, text=True,
        )
        if build.returncode != 0:
            raise AssertionError(f"C++ build failed:\n{build.stderr[:2000]}")
        run = subprocess.run([exe], capture_output=True, text=True, check=True)
    return run.stdout


SCENARIOS = [
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0),
    dict(contrast=1.3, push=0.0, bleach=0.0, amount=1.0),
    dict(contrast=1.0, push=1.0, bleach=0.0, amount=1.0),
    dict(contrast=1.0, push=0.0, bleach=0.5, amount=1.0),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=0.5),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0, dev_fog=0.08),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,
         layer_gamma=(1.25, 1.0, 1.0), layer_dmax=(1.0, 1.0, 0.9), print_density_trim=0.1),
    # --- the per-stage texture model, 3.0. These four are the same order as
    # kScenarios + applyExtras() in ofx/src/test_core.cpp; keep them in step.
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # print halation
         texture_sync=False, prt_halation_amount=1.2,
         prt_halation_radius=9.0, prt_halation_threshold=0.25),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=0.7,          # display tail
         projector_power=1.15, projector_light=(1.05, 1.0, 0.95),
         chroma_expansion=0.4, blue_yellow_amount=0.2,
         output_black=0.03, highlight_softness=0.5),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # neg midtone
         midtone_expansion=0.3),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # print grain
         texture_sync=False, prt_grain_amount=0.5, prt_grain_size=0.0,
         prt_grain_density=1.0, prt_grain_colour=0.35),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # print only
         processing_mode=2),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # light wrap
         light_wrap_amount=1.2, light_wrap_radius=20.0,
         light_wrap_threshold=0.2, light_wrap_colour=(1.0, 0.7, 0.4)),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # printer power
         printer_power=0.8),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # ACEScct input
         input_transfer="acescct"),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # printer points
         printer_points=(28.0, 25.0, 22.0)),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # lamp ceiling
         printer_points=(33.0, 25.0, 17.0), lamp_ceiling=32.0,
         ceiling_softness=0.4),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # print bleach
         prt_bleach=0.7),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # input condition
         input_range=16.0, target_range=5.0, saturation_aware=0.6),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # digital look
         processing_mode=3, digital_contrast=1.4, digital_pivot=0.18),
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0,          # stock lab
         neg_toe_scale=1.8, neg_shoulder_scale=1.4, neg_dmin_offset=0.04,
         prt_toe_scale=1.3, prt_shoulder_scale=0.7, prt_dmin_offset=0.03),
] + [
    dict(contrast=1.0, push=0.0, bleach=0.0, amount=1.0, input_transfer=space)
    for space in ("aces", "davinci_wide", "logc3", "slog3", "redlog3g10")
]

# Grain is sampled noise: two implementations never produce the same samples, so
# the print-grain scenario is compared as an amplitude (see the frame section)
# instead of per value.
STOCHASTIC = {10}


def _parse(text):
    rows, frames, edges, edges_mtf = [], [], [], []
    for line in text.strip().splitlines():
        if line.startswith("stock,") or line.startswith("frame,stock,"):
            continue
        if line.startswith("frame,"):
            _, sidx, level, sd = line.split(",")
            frames.append((int(sidx), int(level), float(sd)))
            continue
        if line.startswith("edge,") or line.startswith("edge_mtf,"):
            tag, sidx, far, near = line.split(",")
            (edges if tag == "edge" else edges_mtf).append(
                (int(sidx), float(far), float(near)))
            continue
        parts = line.split(",")
        rows.append((
            int(parts[0]), int(parts[1]), int(parts[2]),
            np.array([float(parts[3]), float(parts[4]), float(parts[5])]),
        ))
    return rows, frames, edges, edges_mtf


class TestOfxCoreMatchesEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.frames, cls.edges, cls.edges_mtf = _parse(_build_and_run())
        cls.names = list(stocks.all_stocks())

    def test_every_stock_and_control_matches(self):
        worst, worst_at = 0.0, None
        previous = None
        for idx, scenario, probe_i, got in self.rows:
            if scenario in STOCHASTIC:
                continue
            # Non-spatial probes share a calibration for each scenario.
            if previous != (idx, scenario):
                previous = (idx, scenario)
                batch = pipeline.chain(
                    PROBES[None, :, :], stocks.get(self.names[idx]),
                    input_is_linear=False, display=False, halation_amount=0,
                    grain_amount=0, **SCENARIOS[scenario])[0]
            if scenario in (7, 12):
                # A spatial effect must see each isolated one-pixel plate.
                want = pipeline.chain(
                    PROBES[probe_i][None, None, :], stocks.get(self.names[idx]),
                    input_is_linear=False, display=False, halation_amount=0,
                    grain_amount=0, **SCENARIOS[scenario])[0, 0]
            else:
                want = batch[probe_i]
            self.assertTrue(np.isfinite(got).all() and np.isfinite(want).all(),
                            (idx, scenario, probe_i, got, want))
            err = float(np.abs(got - want).max())
            if err > worst:
                worst, worst_at = err, (self.names[idx], scenario, probe_i)
        # float32 in the plugin versus float64 in the engine. The steepest case
        # (layer gamma trim plus print aim trim) diverges by 3e-4, which is a
        # third of one code value in 10-bit; the default scenarios sit at 1e-5.
        self.assertLess(worst, 5e-4, f"worst {worst:.2e} at {worst_at}")

    def test_camera_spaces_decode_middle_grey(self):
        grey_codes = {
            "aces": 0.4135884025,
            "davinci_wide": 0.3360432724,
            "logc3": 0.3910068320,
            "slog3": 420.0 / 1023.0,
            "redlog3g10": 1.0 / 3.0,
        }
        for space, code in grey_codes.items():
            with self.subTest(space=space):
                rgb = pipeline.decode_transfer(np.full(3, code), space)
                np.testing.assert_allclose(rgb, 0.18, atol=2e-6, rtol=0)

    def test_print_grain_amplitude_matches_engine(self):
        """Grain samples cannot cross generators; its amplitude and density
        envelope can, and those are what a wrong scale would move.

        4096 samples per point, so the standard deviation itself is known to
        about 1.1%; the gate is 5%, four times that. It is still far too narrow
        to survive the 26% error a missing sigma normalisation makes, which is
        the mistake it exists to catch.
        """
        self.assertTrue(self.frames, "the harness printed no frame section")
        for idx, level_i, sd_cpp in self.frames:
            stock = stocks.get(self.names[idx])
            level = (0.18, 0.02)[level_i]
            patch = np.full((64, 64, 3), level)
            kw = dict(input_is_linear=True, halation_amount=0, grain_amount=0,
                      mtf_acutance=0.0, mtf_softness=0.0, display=False,
                      texture_sync=False)
            quiet = pipeline.chain(patch, stock, prt_grain_amount=0.0, **kw)
            loud = pipeline.chain(patch, stock, prt_grain_amount=0.5,
                                  prt_grain_size=0.0, prt_grain_density=1.0,
                                  prt_grain_colour=0.35, **kw)
            sd_py = float((loud[..., 0] - quiet[..., 0]).std())
            if sd_py < 1e-9 and sd_cpp < 1e-9:
                continue
            ratio = sd_cpp / max(sd_py, 1e-12)
            self.assertLess(abs(ratio - 1.0), 0.05,
                            f"{self.names[idx]} level {level}: C++ {sd_cpp:.4e} "
                            f"vs engine {sd_py:.4e}")


    def test_mid_grey_is_neutral_in_both(self):
        for idx, scenario, probe_i, got in self.rows:
            kw = SCENARIOS[scenario]
            # bleach greys the frame on purpose, print halation tints it red by
            # design, blue-vs-yellow is a tint control, and grain is noise: none
            # of them is expected to stay neutral. Print Only treats the input as
            # a scanned negative, so the printer's balance no longer aims at
            # mid-grey. Midtone expansion is applied in density, where it
            # amplifies the float32 calibration residual past this budget; the
            # parity gate above still bounds both against the engine.
            tinted = (kw.get("printer_points") not in (None, (25.0, 25.0, 25.0))
                      or kw.get("printer_power") or kw.get("lamp_ceiling", 50.0) != 50.0)
            # The fixed probe is the calibration grey for the legacy cases.
            # Each camera log has its own code value for 18% grey.
            if scenario >= 21:
                continue
            if (probe_i != 9 or kw.get("bleach") or kw.get("prt_halation_amount")
                    or kw.get("blue_yellow_amount") or kw.get("midtone_expansion")
                    or kw.get("processing_mode") or tinted
                    or scenario in STOCHASTIC):
                continue
            # same float32 budget as the parity gate above
            spread = float(got.max() - got.min())
            self.assertLess(spread, 5e-4, f"{self.names[idx]} scenario {scenario}: {spread:.2e}")

    def test_print_mtf_does_not_reach_across_the_frame(self):
        """The print's MTF is spatial: a small kernel, no frame-wide mixing.

        Same patch and columns as the halation check. The kernel is 3 px wide,
        so a column 43 px away must be bit-identical and the one 4 px away must
        have moved.
        """
        self.assertTrue(self.edges_mtf, "the harness printed no MTF edge section")
        idx, far, near = self.edges_mtf[0]
        self.assertLess(far, 1e-6, f"{self.names[idx]}: print MTF reached the far edge")
        self.assertGreater(near, 1e-4, f"{self.names[idx]}: print MTF did nothing")

    def test_print_halation_does_not_wrap_at_the_frame_edge(self):
        """The shape of the print's bleed, in the core.

        A bright patch sits against the left edge and the far column must stay
        untouched: the padded blur cannot reach 45 px. The engine's half of this
        is in tests/test_contracts.py -- the two kernels are shaped differently,
        so the property is checked in each rather than across both.
        """
        self.assertTrue(self.edges, "the harness printed no edge section")
        idx, far, near = self.edges[0]
        self.assertLess(far, 1e-6, f"{self.names[idx]}: bloom wrapped to the far edge")
        self.assertGreater(near, 1e-3, f"{self.names[idx]}: no bloom beside the patch")

    def test_contrast_actually_holds_mid_grey(self):
        """The reason the OFX plugin can expose Contrast and the DCTL cannot."""
        by_key = {}
        for idx, scenario, probe_i, got in self.rows:
            if probe_i == 9:
                by_key[(idx, scenario)] = float(got.mean())
        for idx in range(len(self.names)):
            a = by_key.get((idx, 0))
            b = by_key.get((idx, 1))
            if a is None or b is None:
                continue
            # mid-grey may move a little with contrast, but not by a stop
            self.assertLess(abs(b - a) / max(a, 1e-6), 0.35,
                            f"{self.names[idx]}: mid-grey moved {a:.4f}->{b:.4f}")


if __name__ == "__main__":
    unittest.main()


class TestPluginPages(unittest.TestCase):
    """Every control a depth defines must reach a page.

    A defined parameter that no page names is invisible in the host, which is how
    print contrast and the printer lights shipped unreachable until 3.2.2: the
    page list for them was built and then never handed to addPage(). This reads
    the page assembly in the source, because the plugin cannot be described
    without a host.
    """

    SRC = os.path.join(SRC_DIR, "filmlab_ofx.cpp")

    @staticmethod
    def _vector(body, name):
        names = []
        # a declaration and a plain assignment (`devPage = {...}` in the Lab
        # branch) must each be counted once, so one pattern covers both forms
        pattern = r'(?:std::vector<const char \*>\s*)?%s\s*=\s*\{(.*?)\};' % name
        for m in re.finditer(pattern, body, re.S):
            names += re.findall(r"P_\w+", m.group(1))
        for m in re.finditer(r'%s\.insert\(%s\.end\(\), \{([^}]*)\}\)' % (name, name), body):
            names += re.findall(r"P_\w+", m.group(1))
        names += re.findall(r'%s\.push_back\((P_\w+)\)' % name, body)
        return names

    def test_every_control_reaches_a_page(self):
        with open(self.SRC) as stream:
            src = stream.read()
        body = src[src.index("static OfxStatus describeInContext"):
                   src.index("// ---------------------------------------------------------------- texture sync")]
        define = r'define(?:Double|Bool|Int|Choice|Gauge)\(set, (P_\w+)'
        # The dedicated Negative Space effect returns early with its own
        # controls; audit its pages separately so they do not leak into the
        # flagship depths as "defined but unplaced".
        neg_start = body.index("    if (stage == FilmStage::NegativeSpace) {")
        neg_end = body.index("    int groupIndex = 0;",
                             body.index("return kOfxStatOK;", neg_start))
        neg_blk = body[neg_start:neg_end]
        shared = body[:neg_start] + body[neg_end:body.index("// --- Light stops here")]
        # Film format and rendering mode are declared in menu order before
        # the Light return, under the same depth guard as Studio and Lab.
        guard = re.search(r"^    if \(gDepth>0\) \{(.*?)^    \}", shared, re.S | re.M)
        self.assertIsNotNone(guard)
        film_options = set(re.findall(define, guard.group(1)))
        self.assertEqual(film_options, {"P_TEX_FORMAT", "P_MODE"})
        guarded = r"^    if \(gDepth>0\) \{(.*?)^    \}"
        blocks = re.findall(guarded, shared, re.S | re.M)
        self.assertEqual(len(blocks), 2, "audit all depth-specific definitions")
        film_options.update(re.findall(define, blocks[1]))
        base = set(re.findall(define, re.sub(guarded, "", shared, flags=re.S | re.M)))
        neg_pages_match = re.search(
            r'static const std::vector<StagePage> negativeSpacePages = \{(.*?)\n\s*\};',
            src, re.S)
        self.assertIsNotNone(neg_pages_match, "Negative Space page table moved")
        neg_pages = re.findall(r"P_\w+", neg_pages_match.group(1))
        neg_defined = set(re.findall(define, neg_blk))
        self.assertEqual(sorted(neg_defined - set(neg_pages)), [],
                         "NegativeSpace: defined but on no page")
        self.assertEqual(sorted({c for c in neg_pages if neg_pages.count(c) > 1}), [],
                         "NegativeSpace: control on two pages")
        light_blk = body[body.index("// --- Light stops here"):
                         body.index("    // --- Studio and Lab")]
        studio_blk = body[body.index("    // --- Studio and Lab"):
                          body.index("if (gDepth == 2) {")]
        lab_blk = body[body.index("if (gDepth == 2) {"):body.index("// Pages follow")]
        depths = {
            "Light": base | set(re.findall(define, light_blk)),
            "Studio": base | film_options | set(re.findall(define, studio_blk)),
            "Lab": base | film_options | set(re.findall(define, studio_blk)) | set(re.findall(define, lab_blk)),
        }

        self.assertIn("for (const auto &page : lightPages())", light_blk)
        light_table = src.split(" &lightPages() {", 1)[1].split("return pages;", 1)[0]
        light_pages = re.findall(r"P_\w+", light_table)
        self.assertEqual(len(light_pages), len(set(light_pages)))
        # every addPage() in the Studio/Lab half is reachable; its children are
        # either one of the page vectors or an inline brace list. Modelling the
        # call this way means a new page is audited without touching the test,
        # and an orphaned vector still counts as invisible.
        studio_half = body[body.index("    // --- Studio and Lab"):]
        studio_pages = []
        page_calls = re.findall(r'addPage\(set, "page\w+", "[^"]+",\s*(\{[^}]*\}|\w+)\)',
                                studio_half)
        self.assertTrue(page_calls, "the page assembly moved; update this audit")
        for arg in page_calls:
            if arg.startswith("{"):
                studio_pages += re.findall(r"P_\w+", arg)
            else:
                studio_pages += self._vector(body, arg)
        # The serialized workflow index is secret (checked by test_presets.h).
        # Audit the actual visible replacement and every creative control.
        self.assertNotIn("P_PRESET", studio_pages)
        factory = re.findall(r'"(factory\w+)"', " ".join(page_calls))
        self.assertCountEqual(factory, [
            "factoryLook", "factoryMode", "factoryIntensity", "factoryStockLock",
            "factoryPrintLock", "factoryTrimLock", "factoryTextureLock",
            "factoryReset", "factoryModified",
        ])
        for depth, defined in depths.items():
            if depth != "Light":
                self.assertIn("P_PRESET", defined)
                defined = defined - {"P_PRESET"}
            pages = light_pages if depth == "Light" else studio_pages
            missing = sorted(defined - set(pages))
            self.assertEqual(missing, [], f"{depth}: defined but on no page: {missing}")
            if depth != "Light":
                twice = sorted({c for c in pages if pages.count(c) > 1})
                self.assertEqual(twice, [], f"{depth}: control on two pages: {twice}")


class TestOfxBundle(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "darwin", "macOS OFX bundle build test")
    def test_builds_and_loads(self):
        """Compiles the plugin and dlopens it the way a host would."""
        script = os.path.join(ROOT, "ofx", "build.sh")
        result = subprocess.run(["sh", script], capture_output=True, text=True, timeout=300)
        self.assertEqual(result.returncode, 0,
                         f"build failed:\n{(result.stderr or result.stdout)[-2000:]}")
        identifiers = set(re.findall(r"\[\d+\]\s+(com\.filmlab\.ofx[.a-z_]*)", result.stdout))
        self.assertEqual(identifiers, {
            "com.filmlab.ofx", "com.filmlab.ofx.light", "com.filmlab.ofx.lab",
            "com.filmlab.ofx.lens", "com.filmlab.ofx.lookdev",
            "com.filmlab.ofx.negative", "com.filmlab.ofx.print",
            "com.filmlab.ofx.negative_space", "com.filmlab.ofx.diffusion",
        })
        self.assertIn("OK", result.stdout)

    def test_generated_stock_table_is_current(self):
        """The C++ table must match stocks.py, or the two plugins disagree."""
        before = open(os.path.join(SRC, "stocks_generated.h")).read()
        subprocess.run(["python3", os.path.join(ROOT, "tools", "gen_stocks.py")],
                       check=True, capture_output=True)
        after = open(os.path.join(SRC, "stocks_generated.h")).read()
        self.assertEqual(before, after, "stocks_generated.h was stale; rerun tools/gen_stocks.py")


class TestBitDepth(unittest.TestCase):
    """8/16/32-bit: the conversion must be correct, not merely present.

    Compares each depth against the float pipeline fed the same quantised input,
    so the only difference measured is our packing, not the precision the format
    already threw away.
    """

    def test_byte_short_and_float_agree(self):
        cc = shutil.which("clang++") or shutil.which("c++") or shutil.which("g++")
        if cc is None:
            raise unittest.SkipTest("no C++ compiler available")
        with tempfile.TemporaryDirectory() as d:
            exe = os.path.join(d, "test_depth")
            build = subprocess.run(
                [cc, "-std=c++17", "-O2", "-I", SRC, os.path.join(SRC, "test_depth.cpp"),
                 "-o", exe],
                capture_output=True, text=True,
            )
            self.assertEqual(build.returncode, 0, build.stderr[-2000:])
            run = subprocess.run([exe], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("byte", run.stdout)
        self.assertIn("ok", run.stdout)
        self.assertNotIn("FAIL", run.stdout)
