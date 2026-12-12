"""Popisy parametrov AOS 047 Opening Gap Fill Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "m": dict(group=GROUPS[0], title="Min. gap (body)"),
    **frame_params(),
}
