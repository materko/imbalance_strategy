"""Metadáta AOS 019 VWAP Deviation Mean Reversion Pro 1.0 pre webapp (spoločné pre AOS 007–011 v `aosdonchian.frame`)."""

from __future__ import annotations

from ..aosbbrev.range import RANGE_FEATURES as FEATURES
from ..aosbbrev.range import RANGE_NOTES as PARAM_NOTES
from ..aosbbrev.range import RANGE_REMOVED as FRAME_REMOVED
from ..aosdonchian.frame import KIND_TITLES, LAYERS

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

REMOVED_INPUTS: frozenset[str] = FRAME_REMOVED
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()
