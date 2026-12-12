"""Popisy parametrov AOS 007 Donchian Momentum Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="Lookback", tooltip="Maximum / minimum predošlých N sviečok (bez aktuálnej)."),
    **frame_params(),
}
