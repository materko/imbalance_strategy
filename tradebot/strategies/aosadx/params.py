"""Popisy parametrov AOS 014 ADX DMI Trend Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS
from ..aossupertrend.trend import trend_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "diLen": dict(group=GROUPS[0], title="DMI perióda", inline="d"),
    "adxLen": dict(group=GROUPS[0], title="ADX smoothing", inline="d"),
    "threshold": dict(group=GROUPS[0], title="Minimálne ADX"),
    "rising": dict(group=GROUPS[0], title="Vyžadovať rastúce ADX"),
    **trend_params(),
}
