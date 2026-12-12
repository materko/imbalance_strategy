"""Popisy parametrov AOS 023 MACD Divergence Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "fast": dict(group=GROUPS[0], title="Rýchla EMA", inline="m"),
    "slow": dict(group=GROUPS[0], title="Pomalá EMA", inline="m"),
    "sig": dict(group=GROUPS[0], title="Signál"),
    "k": dict(group=GROUPS[0], title="Pivot"),
    **frame_params(),
}
