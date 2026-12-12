"""Metadáta AOS 008 Opening Range Pro 1.0 pre webapp (spoločné pre AOS 007–011 v `aosdonchian.frame`)."""

from __future__ import annotations

from ..aosdonchian.frame import FRAME_FEATURES as FEATURES
from ..aosdonchian.frame import FRAME_NOTES as PARAM_NOTES
from ..aosdonchian.frame import FRAME_REMOVED
from ..aosdonchian.frame import KIND_TITLES, LAYERS

__all__ = ["FEATURES", "INTENTIONAL_DEFAULT_DIFFS", "KIND_TITLES", "LAYERS", "PARAM_NOTES", "REMOVED_INPUTS"]

REMOVED_INPUTS: frozenset[str] = FRAME_REMOVED | frozenset({"rng"})
INTENTIONAL_DEFAULT_DIFFS: frozenset[str] = frozenset()
