"""Popisy parametrov AOS 040 Pairs Spread Signal Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "refData": dict(group=GROUPS[0], title="Referenčný trh", tooltip="Kľúč nástroja (es_databento, mnq_databento, nvda_ibkr …)."),
    "n": dict(group=GROUPS[0], title="Lookback"),
    "m": dict(group=GROUPS[0], title="Z hranica", step=0.1),
    **frame_params(),
}
