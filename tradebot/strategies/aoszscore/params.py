"""Popisy parametrov AOS 021 ZScore Mean Reversion Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosbbrev.range import range_params

GROUPS: tuple[str, ...] = ("01 – Model", "02 – Filtre", "03 – Exekúcia", "04 – Riziko", "🧩 Rozšírenia portu")

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="Lookback"),
    "k": dict(group=GROUPS[0], title="Vstupná odchýlka", step=0.1),
    "zk": dict(group=GROUPS[0], title="SL odchýlka", step=0.1),
    "ze": dict(group=GROUPS[0], title="Výstupná odchýlka", step=0.1),
    **range_params(),
}
