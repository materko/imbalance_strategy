"""Popisy parametrov AOS 054 ATR Pullback Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="EMA"),
    "m": dict(group=GROUPS[0], title="ATR odchýlka", step=0.1),
    **frame_params(),
}
