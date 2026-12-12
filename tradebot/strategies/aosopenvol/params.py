"""Popisy parametrov AOS 046 Opening Volatility Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "rngStart": dict(group=GROUPS[0], title="Pásmo od (HHMM, NY)", inline="r"),
    "rngEnd": dict(group=GROUPS[0], title="Pásmo do", inline="r"),
    "tradeStart": dict(group=GROUPS[0], title="Signál od (HHMM, NY)", inline="t"),
    "tradeEnd": dict(group=GROUPS[0], title="Signál do", inline="t"),
    "m": dict(group=GROUPS[0], title="Rozsah ATR", step=0.1),
    **frame_params(),
}
