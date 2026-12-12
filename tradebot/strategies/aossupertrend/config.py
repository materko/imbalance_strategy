"""Config AOS 012 Supertrend Trend Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `012_Supertrend_Trend_Pro_SK_v1_0.pine` (len lokálne). Vstup: obrat smeru Supertrendu (ATR `stLen` = 10, `stFactor` = 3) nahor → long, nadol → short.
Filtre, stop, trailing, break-even a výstup pri strate trendu sú spoločné pre AOS 012–016 (`aossupertrend.trend`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aossupertrend.trend import TREND_CONSTRAINTS, InitSlT, TrailKindT, TrendFields

__all__ = ["AosSupertrendConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosSupertrendConfig(StrategyConfig, TrendFields):
    """Config AOS 012 Supertrend Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKindT, "slMode": InitSlT}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**TREND_CONSTRAINTS, "stLen": (1, 500), "stFactor": (0.1, 50.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    stLen: int = 10
    stFactor: float = 3.0
    mode: TrailKindT = TrailKindT.INDICATOR
    slMode: InitSlT = InitSlT.INDICATOR

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
