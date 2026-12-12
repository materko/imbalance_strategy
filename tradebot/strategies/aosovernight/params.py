"""Popisy parametrov AOS 035 Overnight Drift Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "winStart": dict(group=GROUPS[0], title="Vstupné okno od (HHMM, NY)", inline="w"),
    "winEnd": dict(group=GROUPS[0], title="do", inline="w"),
    "n": dict(group=GROUPS[0], title="EMA"),
    **frame_params(),
}
