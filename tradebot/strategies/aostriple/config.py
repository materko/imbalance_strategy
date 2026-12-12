"""Config AOS 013 Triple EMA Trend Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `013_Triple_EMA_Trend_Pro_SK_v1_0.pine` (len lokálne). Vstup: model A: prvá sviečka, keď platí EMA 20 > EMA 50 > EMA 200 → long (zrkadlovo short); modely B a C (odraz od rýchlej / strednej EMA v zoradenom trende) sú voliteľné.
Filtre, stop, trailing, break-even a výstup pri strate trendu sú spoločné pre AOS 012–016 (`aossupertrend.trend`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aossupertrend.trend import TREND_CONSTRAINTS, InitSlT, TrailKindT, TrendFields

__all__ = ["AosTripleConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosTripleConfig(StrategyConfig, TrendFields):
    """Config AOS 013 Triple EMA Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKindT, "slMode": InitSlT}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**TREND_CONSTRAINTS, "fastLen": (1, 1000), "midLen": (1, 1000), "slowLen": (1, 2000)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    fastLen: int = 20
    midLen: int = 50
    slowLen: int = 200
    a: bool = True
    b: bool = False
    c: bool = False
    mode: TrailKindT = TrailKindT.CANDLES
    slMode: InitSlT = InitSlT.CANDLE

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
