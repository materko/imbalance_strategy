"""Popisy parametrov AOS 018 RSI Mean Reversion Pro 1.0 pre formulár webapp."""

from __future__ import annotations

from typing import Any

from ..aosbbrev.range import range_params

GROUPS: tuple[str, ...] = ("01 – Model", "02 – Filtre", "03 – Exekúcia", "04 – Riziko", "🧩 Rozšírenia portu")

__all__ = ["GROUPS", "PARAMS"]

PARAMS: dict[str, dict[str, Any]] = {
    "n": dict(group=GROUPS[0], title="RSI perióda"),
    "lowR": dict(group=GROUPS[0], title="Prepredanosť", inline="r"),
    "highR": dict(group=GROUPS[0], title="Prekúpenosť", inline="r"),
    "exitR": dict(group=GROUPS[0], title="Výstup RSI"),
    "farExit": dict(group=GROUPS[0], title="Výstup na opačnom extréme"),
    **range_params(),
}
