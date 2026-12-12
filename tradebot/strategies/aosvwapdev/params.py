"""Popisy parametrov AOS 019 VWAP Deviation Mean Reversion Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosbbrev.range import range_params

GROUPS: tuple[str, ...] = ("01 – Model", "02 – Filtre", "03 – Exekúcia", "04 – Riziko", "🧩 Rozšírenia portu")

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "anchor": dict(group=GROUPS[0], title="Kotva VWAP", tooltip="D = obchodný deň CME, W = týždeň."),
    "k": dict(group=GROUPS[0], title="Vstupná odchýlka", step=0.1),
    "sk": dict(group=GROUPS[0], title="SL odchýlka", step=0.1),
    **range_params(),
}
