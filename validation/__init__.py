"""CHROMA Validation Lab — independent scientific verification infrastructure.

This package is the independent Validation Lab extension. It is deliberately
mathematically independent of the production engine (filmlab/pipeline.py and ofx/src):
no function here calls a production operation under validation, and no operation
under validation shares implementation code with the production path.

Shared interfaces, data schemas and published constants (primaries, white points,
transfer-function breakpoints) are permitted and recorded where used.

All principal computation is float64 on NumPy so the CPU reference is portable
and deterministic on Apple Silicon M1 Pro (no CUDA assumed).
"""

from .oracle import __all__ as _oracle_all  # noqa: F401

__all__ = ["oracle"]
