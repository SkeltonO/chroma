"""Explicit pipeline manifest for CHROMA Negative Space.

A DCTL and the Negative Space OFX node cannot see the nodes beside them.
Callers pass a manifest. `resolve_negative_space` decides which stages run.
Grading still uses `filmlab.fnws` and `filmlab.pipeline`. This module does
not add a second colour engine.

The OFX effect still uses its own input and output menus. It does not read
a manifest yet. Use this contract to configure those menus, or to refuse a
chain that would decode or encode twice.
"""

from dataclasses import dataclass

import numpy as np

from . import fnws, pipeline, spaces

MANIFEST_VERSION = "chroma-pipeline/1"

POSITIONS = (
    "scene_input",
    "after_input_decode",
    "fnws_working",
    "between_negative_and_print",
    "after_print",
    "display_referred",
    "unknown",
)

REPRESENTATIONS = (
    "scene_linear",
    "fnws",
    "negative_density",
    "print_light",
    "display",
)

# Matches the Negative Space OFX input menu and filmlab_fnws.h.
INPUT_ENCODINGS = (
    "srgb",
    "linear_rec709",
    "davinci_intermediate",
    "acescct",
)

OUTPUT_ENCODINGS = (
    "srgb",
    "linear_rec709",
    "rec709_gamma24",
    "fnws",
)

# Tags a manifest may list under upstream or downstream.
TRANSFORMS = (
    "input_decode",
    "fnws_encode",
    "negative_development",
    "dns_density",
    "print_development",
    "display_encode",
)

_TRANSFER_FOR_INPUT = {
    "srgb": "srgb",
    "linear_rec709": "linear",
    "davinci_intermediate": "davinci_wide",
    "acescct": "aces",
}

_PIPELINE_OUTPUT = {
    "srgb": "srgb",
    "rec709_gamma24": "rec709_gamma24",
}


class ChainError(ValueError):
    """The manifest is invalid, or Negative Space must not run here."""


@dataclass(frozen=True)
class PipelineManifest:
    position: str
    representation: str
    input_encoding: str = "linear_rec709"
    output_encoding: str = "linear_rec709"
    working_space: str = "rec709_scene_linear"
    exposure_reference: float = 0.18
    upstream: tuple = ()
    downstream: tuple = ()
    negative_stock: str | None = None
    print_stock: str | None = None
    development: str | None = None
    override: str | None = None

    def to_dict(self):
        return {
            "version": MANIFEST_VERSION,
            "position": self.position,
            "representation": self.representation,
            "input_encoding": self.input_encoding,
            "output_encoding": self.output_encoding,
            "working_space": self.working_space,
            "exposure_reference": self.exposure_reference,
            "upstream": list(self.upstream),
            "downstream": list(self.downstream),
            "negative_stock": self.negative_stock,
            "print_stock": self.print_stock,
            "development": self.development,
            "override": self.override,
        }


@dataclass(frozen=True)
class NegativeSpacePlan:
    status: str
    apply_transfer_decode: bool
    apply_primary_to_dwg: bool
    encode_to_fnws: bool
    grade_in_fnws: bool
    decode_from_fnws: bool
    apply_primary_from_dwg: bool
    apply_output_encode: bool
    input_encoding: str | None
    output_encoding: str | None
    diagnostics: tuple
    confidence: str


def manifest_from_dict(data):
    """Build a manifest. Unknown version or unknown tags raise ChainError."""
    if not isinstance(data, dict):
        raise ChainError("pipeline manifest must be an object")
    version = data.get("version", MANIFEST_VERSION)
    if version != MANIFEST_VERSION:
        raise ChainError(f"unsupported pipeline manifest version {version!r}")
    upstream = tuple(data.get("upstream") or ())
    downstream = tuple(data.get("downstream") or ())
    for tag in upstream + downstream:
        if tag not in TRANSFORMS:
            raise ChainError(f"unknown pipeline transform {tag!r}")
    return PipelineManifest(
        position=data.get("position", "unknown"),
        representation=data.get("representation", "scene_linear"),
        input_encoding=data.get("input_encoding", "linear_rec709"),
        output_encoding=data.get("output_encoding", "linear_rec709"),
        working_space=data.get("working_space", "rec709_scene_linear"),
        exposure_reference=float(data.get("exposure_reference", 0.18)),
        upstream=upstream,
        downstream=downstream,
        negative_stock=data.get("negative_stock"),
        print_stock=data.get("print_stock"),
        development=data.get("development"),
        override=data.get("override"),
    )


def _check_vocab(manifest):
    if manifest.position not in POSITIONS:
        raise ChainError(f"unknown chain position {manifest.position!r}")
    if manifest.representation not in REPRESENTATIONS:
        raise ChainError(f"unknown image representation {manifest.representation!r}")
    if manifest.input_encoding not in INPUT_ENCODINGS:
        raise ChainError(f"unknown Negative Space input {manifest.input_encoding!r}")
    if manifest.output_encoding not in OUTPUT_ENCODINGS:
        raise ChainError(f"unknown Negative Space output {manifest.output_encoding!r}")
    if manifest.working_space != "rec709_scene_linear":
        raise ChainError(
            "Negative Space working space is scene-linear Rec.709 before the "
            f"DWG encode; got {manifest.working_space!r}"
        )
    if manifest.override not in (None, "reject") and manifest.override not in POSITIONS:
        raise ChainError(f"unknown chain override {manifest.override!r}")


def _reject(diagnostics, confidence="manifest"):
    return NegativeSpacePlan(
        status="reject",
        apply_transfer_decode=False,
        apply_primary_to_dwg=False,
        encode_to_fnws=False,
        grade_in_fnws=False,
        decode_from_fnws=False,
        apply_primary_from_dwg=False,
        apply_output_encode=False,
        input_encoding=None,
        output_encoding=None,
        diagnostics=tuple(diagnostics),
        confidence=confidence,
    )


def _passthrough(diagnostics, confidence="manifest"):
    return NegativeSpacePlan(
        status="passthrough",
        apply_transfer_decode=False,
        apply_primary_to_dwg=False,
        encode_to_fnws=False,
        grade_in_fnws=False,
        decode_from_fnws=False,
        apply_primary_from_dwg=False,
        apply_output_encode=False,
        input_encoding=None,
        output_encoding=None,
        diagnostics=tuple(diagnostics),
        confidence=confidence,
    )


def resolve_negative_space(manifest):
    """Return the stages Negative Space may run for this manifest.

    `status` is `apply`, `passthrough` or `reject`. A reject means the node
    must not process. Callers that ignore it will double a transform.
    """
    _check_vocab(manifest)
    notes = []
    confidence = "manifest"
    position = manifest.position
    if manifest.override == "reject":
        return _reject(("override rejects Negative Space at this node",), "override")
    if manifest.override not in (None,):
        position = manifest.override
        confidence = "override"
        notes.append(
            f"override {manifest.override} replaces manifest position {manifest.position}"
        )

    upstream = set(manifest.upstream)
    downstream = set(manifest.downstream)

    if position == "unknown":
        return _reject((
            "chain position is unknown; select it explicitly, do not guess",
        ), confidence)

    if position == "between_negative_and_print" or (
        "dns_density" in upstream and manifest.representation == "negative_density"
    ):
        notes.append(
            "pixels are developed density between Negative and Print; "
            "Negative Space must not decode them or shape them as FNWS"
        )
        return _reject(notes, confidence)

    if "negative_development" in upstream and position in ("scene_input", "after_input_decode"):
        notes.append(
            "a negative has already been developed upstream; "
            "running Negative Space as a camera input would convert twice"
        )
        return _reject(notes, confidence)

    if position in ("scene_input", "after_input_decode") and (
        manifest.representation == "fnws" or "fnws_encode" in upstream
    ):
        notes.append(
            "manifest says this node is a camera or decoded scene input, "
            "but the pixels are already FNWS; set position to fnws_working "
            "or pass an override"
        )
        return _reject(notes, confidence)

    if position == "fnws_working" or manifest.representation == "fnws":
        if manifest.representation not in ("fnws",) and manifest.override != "fnws_working":
            notes.append(
                f"fnws_working expects FNWS code values, got {manifest.representation}"
            )
            return _reject(notes, confidence)
        encode_out = _wants_output_encode(manifest, downstream, notes)
        return NegativeSpacePlan(
            status="apply",
            apply_transfer_decode=False,
            apply_primary_to_dwg=False,
            encode_to_fnws=False,
            grade_in_fnws=True,
            decode_from_fnws=manifest.output_encoding != "fnws",
            apply_primary_from_dwg=manifest.output_encoding != "fnws",
            apply_output_encode=encode_out,
            input_encoding=None,
            output_encoding=None if manifest.output_encoding == "fnws" or not encode_out else manifest.output_encoding,
            diagnostics=tuple(notes),
            confidence=confidence,
        )

    if position in ("display_referred", "after_print") or manifest.representation == "display":
        if manifest.representation == "display" or "display_encode" in upstream or position == "display_referred":
            notes.append(
                "image is already display-referred; Negative Space will not decode it as scene light"
            )
            return _passthrough(notes, confidence)
        notes.append(
            "after print, Negative Space does not run a second print or a camera decode"
        )
        return _passthrough(notes, confidence)

    if manifest.representation != "scene_linear":
        notes.append(
            f"position {position} expects scene-linear RGB, got {manifest.representation}"
        )
        return _reject(notes, confidence)

    # Scene light. Skip a transfer the host or an upstream CST already removed.
    transfer = position == "scene_input" and "input_decode" not in upstream
    if position == "scene_input" and "input_decode" in upstream:
        notes.append("upstream already decoded the input transfer; that decode is suppressed")
        transfer = False
    if position == "after_input_decode":
        transfer = False
        if manifest.input_encoding != "linear_rec709":
            notes.append(
                "after_input_decode ignores the camera transfer; "
                f"input_encoding {manifest.input_encoding} is not applied again"
            )

    encode_out = _wants_output_encode(manifest, downstream, notes)
    return NegativeSpacePlan(
        status="apply",
        apply_transfer_decode=transfer and manifest.input_encoding != "linear_rec709",
        apply_primary_to_dwg=True,
        encode_to_fnws=True,
        grade_in_fnws=True,
        decode_from_fnws=manifest.output_encoding != "fnws",
        apply_primary_from_dwg=manifest.output_encoding != "fnws",
        apply_output_encode=encode_out,
        input_encoding=manifest.input_encoding if transfer else "linear_rec709",
        output_encoding=manifest.output_encoding if encode_out else (
            "fnws" if manifest.output_encoding == "fnws" else "linear_rec709"
        ),
        diagnostics=tuple(notes),
        confidence=confidence,
    )


def _wants_output_encode(manifest, downstream, notes):
    if manifest.output_encoding in ("linear_rec709", "fnws"):
        if "display_encode" in downstream and manifest.output_encoding == "linear_rec709":
            notes.append("downstream owns the display encode; this node leaves scene-linear Rec.709")
        return False
    if "display_encode" in downstream:
        notes.append(
            f"downstream already has a display encode; suppressed second {manifest.output_encoding} encode"
        )
        return False
    return True


def apply_negative_space(rgb, plan, *, exposure=0.0, contrast=1.0, density=0.0):
    """Run a resolved plan. Reject raises. Passthrough copies the input.

    Exposure, contrast and density are the FNWS operations in `filmlab.fnws`.
    Hue, saturation and printer lights stay on the OFX node; this path does
    not reimplement them.
    """
    if plan.status == "reject":
        raise ChainError("; ".join(plan.diagnostics) or "Negative Space rejected this chain")
    src = np.asarray(rgb, dtype=np.float64)
    if plan.status == "passthrough":
        return src.copy()
    if plan.status != "apply":
        raise ChainError(f"unknown plan status {plan.status!r}")

    x = src
    if plan.apply_transfer_decode:
        transfer = _TRANSFER_FOR_INPUT[plan.input_encoding]
        x = pipeline.decode_transfer(x, transfer, signed=True)
    if plan.apply_primary_to_dwg:
        x = spaces.from_rec709(x, "davinci_wide")
    y = fnws.fnws_encode(x) if plan.encode_to_fnws else x
    if plan.grade_in_fnws:
        y = fnws.fnws_add_stops(y, exposure)
        y = fnws.fnws_contrast(y, contrast)
        y = fnws.fnws_density(y, density)
    if plan.decode_from_fnws:
        x = fnws.fnws_decode(y)
    else:
        x = y
    if plan.apply_primary_from_dwg:
        x = spaces.to_rec709(x, "davinci_wide")
    if plan.apply_output_encode:
        x = pipeline.encode_output(x, _PIPELINE_OUTPUT[plan.output_encoding], signed=True)
    return x
