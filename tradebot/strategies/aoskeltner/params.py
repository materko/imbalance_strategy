"""Popisy parametrov AOS 016 Keltner Channel Trend Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS
from ..aossupertrend.trend import trend_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "kcLen": dict(group=GROUPS[0], title="EMA perióda", inline="k"),
    "kcAtr": dict(group=GROUPS[0], title="ATR perióda kanála", inline="k"),
    "kcMult": dict(group=GROUPS[0], title="ATR multiplikátor", step=0.1),
    "nativeMode": dict(group=GROUPS[0], title="Úroveň SL kanála"),
    **trend_params(),
}
