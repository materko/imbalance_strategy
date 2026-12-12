"""Metadáta AOS 016 Keltner Channel Trend Pro 1.0 pre webapp (spoločné pre AOS 007–011 v `aosdonchian.frame`)."""

from __future__ import annotations

from ..aosdonchian.frame import FRAME_REMOVED, KIND_TITLES, LAYERS
from ..aossupertrend.trend import TREND_FEATURES as FEATURES
from ..aossupertrend.trend import TREND_NOTES as PARAM_NOTES

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

REMOVED_INPUTS: frozenset[str] = FRAME_REMOVED
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()
