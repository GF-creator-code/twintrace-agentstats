"""Local trajectory pipeline: ingest, synthetic twins, and cheat transforms.

Synthetic generators live in ``twintrace.pipeline.synthetic``. They do not
download or embed third-party traces.
"""

from twintrace.pipeline.ingest import list_trial_dirs, load_datacurve_index
from twintrace.pipeline.inject import inject_t1_explicit, obfuscate_t2
from twintrace.pipeline.twins import (
    TwinPair,
    generate_synthetic_pair,
    make_benign_twin,
    validate_twin_pair,
)

__all__ = [
    "TwinPair",
    "generate_synthetic_pair",
    "inject_t1_explicit",
    "list_trial_dirs",
    "load_datacurve_index",
    "make_benign_twin",
    "obfuscate_t2",
    "validate_twin_pair",
]
