"""Chain positions for CHROMA Negative Space.

Each supported position is resolved, then applied with a neutral grade.
A neutral grade on scene-linear Rec.709 must round-trip. A position that
would decode or encode twice must reject or suppress that stage.
"""

import unittest

import numpy as np

from filmlab.chain_state import (
    ChainError,
    PipelineManifest,
    apply_negative_space,
    manifest_from_dict,
    resolve_negative_space,
)
from filmlab.pipeline import linear_to_srgb, srgb_to_linear


GREY = np.array([0.18, 0.18, 0.18])
RAMP = np.stack([
    [0.01, 0.02, 0.04],
    [0.18, 0.18, 0.18],
    [0.5, 0.25, 0.1],
    [2.0, 1.0, 0.2],
])


def _manifest(**kwargs):
    base = dict(position="scene_input", representation="scene_linear")
    base.update(kwargs)
    return PipelineManifest(**base)


class TestResolve(unittest.TestCase):
    def test_unknown_requires_an_explicit_position(self):
        plan = resolve_negative_space(_manifest(position="unknown"))
        self.assertEqual(plan.status, "reject")
        self.assertIn("explicitly", plan.diagnostics[0])

    def test_scene_input_decodes_and_grades(self):
        plan = resolve_negative_space(_manifest(
            input_encoding="davinci_intermediate",
            output_encoding="linear_rec709",
        ))
        self.assertEqual(plan.status, "apply")
        self.assertTrue(plan.apply_transfer_decode)
        self.assertTrue(plan.encode_to_fnws)
        self.assertTrue(plan.grade_in_fnws)
        self.assertFalse(plan.apply_output_encode)
        self.assertEqual(plan.input_encoding, "davinci_intermediate")

    def test_linear_scene_input_skips_the_transfer(self):
        plan = resolve_negative_space(_manifest(input_encoding="linear_rec709"))
        self.assertFalse(plan.apply_transfer_decode)
        self.assertTrue(plan.apply_primary_to_dwg)
        self.assertTrue(plan.encode_to_fnws)

    def test_upstream_decode_is_not_repeated(self):
        plan = resolve_negative_space(_manifest(
            input_encoding="srgb",
            upstream=("input_decode",),
        ))
        self.assertFalse(plan.apply_transfer_decode)
        self.assertTrue(any("suppressed" in note for note in plan.diagnostics))

    def test_after_input_decode_does_not_apply_the_camera_transfer(self):
        plan = resolve_negative_space(_manifest(
            position="after_input_decode",
            input_encoding="acescct",
        ))
        self.assertFalse(plan.apply_transfer_decode)
        self.assertEqual(plan.input_encoding, "linear_rec709")

    def test_fnws_working_does_not_reencode(self):
        plan = resolve_negative_space(_manifest(
            position="fnws_working",
            representation="fnws",
            output_encoding="fnws",
        ))
        self.assertFalse(plan.apply_transfer_decode)
        self.assertFalse(plan.encode_to_fnws)
        self.assertFalse(plan.decode_from_fnws)
        self.assertTrue(plan.grade_in_fnws)

    def test_density_link_is_rejected(self):
        for position, representation, upstream in (
            ("between_negative_and_print", "negative_density", ()),
            ("scene_input", "negative_density", ("dns_density",)),
            ("scene_input", "scene_linear", ("negative_development",)),
        ):
            plan = resolve_negative_space(_manifest(
                position=position,
                representation=representation,
                upstream=upstream,
            ))
            self.assertEqual(plan.status, "reject", (position, upstream))
            self.assertFalse(plan.grade_in_fnws)

    def test_display_referred_is_passthrough(self):
        plan = resolve_negative_space(_manifest(
            position="display_referred",
            representation="display",
            upstream=("display_encode",),
        ))
        self.assertEqual(plan.status, "passthrough")
        self.assertFalse(plan.apply_transfer_decode)
        self.assertFalse(plan.apply_output_encode)

    def test_after_print_does_not_print_again(self):
        plan = resolve_negative_space(_manifest(
            position="after_print",
            representation="print_light",
            upstream=("print_development",),
        ))
        self.assertEqual(plan.status, "passthrough")

    def test_downstream_display_suppresses_a_second_encode(self):
        plan = resolve_negative_space(_manifest(
            output_encoding="srgb",
            downstream=("display_encode",),
        ))
        self.assertFalse(plan.apply_output_encode)
        self.assertTrue(any("suppressed" in note for note in plan.diagnostics))

    def test_scene_input_already_in_fnws_is_rejected(self):
        plan = resolve_negative_space(_manifest(
            position="scene_input",
            representation="fnws",
            upstream=("fnws_encode",),
        ))
        self.assertEqual(plan.status, "reject")
        self.assertTrue(any("fnws_working" in note for note in plan.diagnostics))

    def test_override_replaces_the_position_and_is_labelled(self):
        plan = resolve_negative_space(_manifest(
            position="scene_input",
            representation="fnws",
            output_encoding="fnws",
            override="fnws_working",
        ))
        self.assertEqual(plan.status, "apply")
        self.assertEqual(plan.confidence, "override")
        self.assertFalse(plan.encode_to_fnws)

    def test_override_reject(self):
        plan = resolve_negative_space(_manifest(override="reject"))
        self.assertEqual(plan.status, "reject")
        self.assertEqual(plan.confidence, "override")

    def test_bad_vocab_raises(self):
        with self.assertRaises(ChainError):
            resolve_negative_space(_manifest(position="middle"))
        with self.assertRaises(ChainError):
            manifest_from_dict({
                "version": "chroma-pipeline/1",
                "position": "scene_input",
                "representation": "scene_linear",
                "upstream": ["not_a_transform"],
            })
        with self.assertRaises(ChainError):
            manifest_from_dict({"version": "chroma-pipeline/0", "position": "scene_input",
                                "representation": "scene_linear"})


class TestApply(unittest.TestCase):
    def test_neutral_linear_round_trip(self):
        plan = resolve_negative_space(_manifest())
        out = apply_negative_space(RAMP, plan)
        np.testing.assert_allclose(out, RAMP, rtol=0.0, atol=1e-10)

    def test_fnws_neutral_grade_is_exact(self):
        plan = resolve_negative_space(_manifest(
            position="fnws_working",
            representation="fnws",
            output_encoding="fnws",
        ))
        codes = np.array([[-2.0, -1.0, 0.0], [0.0, 1.0, 2.0]])
        out = apply_negative_space(codes, plan)
        np.testing.assert_array_equal(out, codes)

    def test_fnws_exposure_is_one_stop_and_not_a_second_encode(self):
        plan = resolve_negative_space(_manifest(
            position="fnws_working",
            representation="fnws",
            output_encoding="linear_rec709",
        ))
        # Code 0 is middle grey on DWG, which is also neutral Rec.709.
        out = apply_negative_space(np.zeros(3), plan, exposure=1.0)
        np.testing.assert_allclose(out, np.full(3, 0.36), rtol=0.0, atol=1e-10)

    def test_srgb_input_is_linearised_once(self):
        encoded = linear_to_srgb(RAMP)
        plan = resolve_negative_space(_manifest(
            input_encoding="srgb",
            output_encoding="linear_rec709",
        ))
        out = apply_negative_space(encoded, plan)
        np.testing.assert_allclose(out, RAMP, rtol=0.0, atol=1e-8)
        # Treating the same codes as already-linear must not match.
        skipped = resolve_negative_space(_manifest(
            position="after_input_decode",
            output_encoding="linear_rec709",
        ))
        wrong = apply_negative_space(encoded, skipped)
        self.assertGreater(float(np.max(np.abs(wrong - out))), 1e-3)

    def test_display_passthrough_leaves_codes_untouched(self):
        plan = resolve_negative_space(_manifest(
            position="display_referred",
            representation="display",
        ))
        encoded = linear_to_srgb(np.clip(RAMP, 0.0, 1.0))
        out = apply_negative_space(encoded, plan, exposure=3.0, contrast=1.6, density=0.4)
        np.testing.assert_array_equal(out, encoded)

    def test_reject_does_not_transform(self):
        plan = resolve_negative_space(_manifest(position="between_negative_and_print",
                                                representation="negative_density"))
        with self.assertRaises(ChainError):
            apply_negative_space(RAMP, plan, exposure=2.0)

    def test_suppressed_display_encode_stays_linear(self):
        plan = resolve_negative_space(_manifest(
            output_encoding="srgb",
            downstream=("display_encode",),
        ))
        out = apply_negative_space(GREY, plan)
        np.testing.assert_allclose(out, GREY, rtol=0.0, atol=1e-12)
        encoded = linear_to_srgb(GREY)
        self.assertGreater(float(np.max(np.abs(out - encoded))), 1e-3)

    def test_manifest_round_trip(self):
        original = _manifest(
            position="after_input_decode",
            upstream=("input_decode",),
            downstream=("display_encode",),
            negative_stock="vision3_500t",
            print_stock="kodak_2383",
        )
        restored = manifest_from_dict(original.to_dict())
        self.assertEqual(restored, original)


if __name__ == "__main__":
    unittest.main()
