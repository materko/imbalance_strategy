"""Config AOS 023 MACD Divergence Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `023_MACD_Divergence_Pro_SK_v1_0.pine` (len lokálne). Vstup: potvrdený pivot low nižší než predošlý a MACD (12, 26) na ňom vyššie než na predošlom → long; zrkadlovo short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosMacdDivConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosMacdDivConfig(StrategyConfig, FrameFields):
    """Config AOS 023 MACD Divergence Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "fast": (1, 500), "slow": (2, 500), "sig": (1, 500), "k": (1, 50)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    fast: int = 12
    slow: int = 26
    sig: int = 9
    k: int = 5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
