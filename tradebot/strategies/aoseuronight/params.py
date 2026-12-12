"""Popisy parametrov AOS 059 European Overnight Drift Research 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosfirsthalf.research import GROUPS, research_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    **research_params(),
}
