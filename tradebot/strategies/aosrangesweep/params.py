"""Popisy parametrov AOS 020 Range Liquidity Sweep Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosbbrev.range import range_params

GROUPS: tuple[str, ...] = ("01 – Model", "02 – Filtre", "03 – Exekúcia", "04 – Riziko", "🧩 Rozšírenia portu")

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="Lookback"),
    "sweep": dict(group=GROUPS[0], title="Minimálny sweep (tick)"),
    "widthATR": dict(group=GROUPS[0], title="Minimálna šírka / ATR", step=0.1),
    **range_params(),
}
