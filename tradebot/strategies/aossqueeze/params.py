"""Popisy parametrov AOS 009 Volatility Squeeze Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="Dĺžka BB/KC"),
    "bbMult": dict(group=GROUPS[0], title="BB násobok", step=0.1),
    "kcMult": dict(group=GROUPS[0], title="KC násobok", step=0.1),
    "window": dict(group=GROUPS[0], title="Platnosť squeeze (sviečky)"),
    **frame_params(),
}
