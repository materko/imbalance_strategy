"""Config AOS 008 Opening Range Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `008_Opening_Range_Pro_SK_v1_0.pine` (len lokálne). Vstup: rozsah = high / low sviečok otvorených 9:30–9:45 New York (`rngStartHHMM`–`rngEndHHMM`); po jeho skončení prvé zavretie nad high (pod low), keď predošlé zavretie bolo ešte vnútri. Len pre TF ≤ 15m.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosOrbConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosOrbConfig(StrategyConfig, FrameFields):
    """Config AOS 008 Opening Range Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "rngStartHHMM": (0, 2359), "rngEndHHMM": (0, 2400)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    rngStartHHMM: int = 930           # Pine `rng` "0930-0945", America/New_York
    rngEndHHMM: int = 945
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
