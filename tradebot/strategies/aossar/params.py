"""Popisy parametrov AOS 015 Parabolic SAR Trend Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS
from ..aossupertrend.trend import trend_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "start": dict(group=GROUPS[0], title="SAR Start", step=0.01, inline="s"),
    "inc": dict(group=GROUPS[0], title="SAR Increment", step=0.01, inline="s"),
    "maximum": dict(group=GROUPS[0], title="SAR Maximum", step=0.01),
    **trend_params(),
}
