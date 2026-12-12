"""Popisy parametrov AOS 062 Time Series Momentum Research 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosfirsthalf.research import GROUPS, research_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "months": dict(group=GROUPS[0], title="Lookback (mesiace)"),
    **research_params(),
}
