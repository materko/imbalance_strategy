"""Popisy parametrov AOS 004 VWAP Trend Pro 1.0 pre formulár webapp (spoločné polia z AOS 003)."""

from __future__ import annotations

from typing import Any

from ..aosema.params import GROUPS, trend_params

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "anchor1": dict(group=GROUPS[0], title="Ukotvenie VWAP 1", inline="anc",
                    tooltip="Denný = od 18:00 New York (obchodný deň CME), týždenný, mesačný."),
    "anchor2": dict(group=GROUPS[0], title="Ukotvenie VWAP 2", inline="anc", tooltip="Pre model D a filter smeru."),
    **trend_params("VWAP"),
}
