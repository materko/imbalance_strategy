"""Popisy parametrov AOS 013 Triple EMA Trend Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS
from ..aossupertrend.trend import trend_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "fastLen": dict(group=GROUPS[0], title="Rýchla EMA", inline="e"),
    "midLen": dict(group=GROUPS[0], title="Stredná EMA", inline="e"),
    "slowLen": dict(group=GROUPS[0], title="Pomalá EMA", inline="e"),
    "a": dict(group=GROUPS[0], title="A – Zoradenie EMA"),
    "b": dict(group=GROUPS[0], title="B – Odraz od rýchlej EMA"),
    "c": dict(group=GROUPS[0], title="C – Odraz od strednej EMA"),
    **trend_params(),
}
