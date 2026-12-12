"""Popisy parametrov AOS 011 ROC Momentum Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="ROC dĺžka"),
    "threshold": dict(group=GROUPS[0], title="ROC hranica (%)", step=0.05),
    **frame_params(),
}
