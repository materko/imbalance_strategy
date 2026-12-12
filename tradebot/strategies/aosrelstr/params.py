"""Popisy parametrov AOS 037 NQ ES Relative Strength Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosdonchian.frame import GROUPS, frame_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "refData": dict(group=GROUPS[0], title="Referenčný trh", tooltip="Kľúč nástroja (es_databento, mnq_databento, nvda_ibkr …)."),
    "n": dict(group=GROUPS[0], title="Lookback"),
    "m": dict(group=GROUPS[0], title="Rozdiel ROC (%)", step=0.05),
    **frame_params(),
}
