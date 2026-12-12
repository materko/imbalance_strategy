"""Popisy parametrov AOS 057 First Half Hour Momentum Research 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosfirsthalf.research import GROUPS, research_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "threshold": dict(group=GROUPS[0], title="Min. absolútny výnos (%)", step=0.01),
    **research_params(),
}
