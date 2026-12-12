"""Popisy parametrov AOS 025 Double Top Bottom Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "k": dict(group=GROUPS[0], title="Pivot"),
    "tol": dict(group=GROUPS[0], title="Tolerancia ATR", step=0.05),
    **frame_params(),
}
