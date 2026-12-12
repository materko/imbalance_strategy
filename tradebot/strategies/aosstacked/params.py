"""Popisy parametrov AOS 028 Stacked Imbalance Proxy Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "k": dict(group=GROUPS[0], title="Počet sviečok"),
    "m": dict(group=GROUPS[0], title="Min. podiel delta", step=0.05),
    **frame_params(),
}
