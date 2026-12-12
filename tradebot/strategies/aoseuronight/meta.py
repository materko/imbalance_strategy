"""Metadáta AOS 059 European Overnight Drift Research 1.0 pre webapp (spoločné pre AOS 007–011 v `aosdonchian.frame`)."""

from __future__ import annotations

from ..aosfirsthalf.research import KIND_TITLES, LAYERS
from ..aosfirsthalf.research import RESEARCH_FEATURES as FEATURES
from ..aosfirsthalf.research import RESEARCH_NOTES as PARAM_NOTES
from ..aosfirsthalf.research import RESEARCH_REMOVED as FRAME_REMOVED

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

REMOVED_INPUTS: frozenset[str] = FRAME_REMOVED
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()
