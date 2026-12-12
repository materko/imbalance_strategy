"""Popisy parametrov AOS 008 Opening Range Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "rngStartHHMM": dict(group=GROUPS[0], title="Range od (HHMM, NY)", inline="r", tooltip="930 = 9:30 New York."),
    "rngEndHHMM": dict(group=GROUPS[0], title="Range do (HHMM, NY)", inline="r"),
    **frame_params(),
}
