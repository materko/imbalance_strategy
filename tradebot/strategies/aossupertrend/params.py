"""Popisy parametrov AOS 012 Supertrend Trend Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS
from ..aossupertrend.trend import trend_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "stLen": dict(group=GROUPS[0], title="Supertrend ATR"),
    "stFactor": dict(group=GROUPS[0], title="Supertrend faktor", step=0.1),
    **trend_params(),
}
