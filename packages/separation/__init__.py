"""Source separation services for MELO."""

from packages.separation.demucs import SeparationResult, separate_vocals_instrumental
from packages.separation.instruments import (
    InstrumentSeparationResult,
    separate_instruments,
)

__all__ = [
    "SeparationResult",
    "separate_vocals_instrumental",
    "InstrumentSeparationResult",
    "separate_instruments",
]
