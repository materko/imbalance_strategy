"""Popisy parametrov AOS 061 Volatility ORB Research 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosfirsthalf.research import GROUPS, research_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "len": dict(group=GROUPS[0], title="História denných výnosov"),
    "k": dict(group=GROUPS[0], title="Násobok dennej odchýlky", step=0.1),
    "filter": dict(group=GROUPS[0], title="Filter volatility", inline="f"),
    "pct": dict(group=GROUPS[0], title="Min. percentil volatility", inline="f"),
    **research_params(),
}
