"""Popisy parametrov AOS 033 London Sweep Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "rngStart": dict(group=GROUPS[0], title="Pásmo od (HHMM, Londýn)", inline="r"),
    "rngEnd": dict(group=GROUPS[0], title="Pásmo do", inline="r"),
    "tradeStart": dict(group=GROUPS[0], title="Signál od (HHMM, Londýn)", inline="t"),
    "tradeEnd": dict(group=GROUPS[0], title="Signál do", inline="t"),
    **frame_params(),
}
