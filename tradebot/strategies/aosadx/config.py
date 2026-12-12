"""Config AOS 014 ADX DMI Trend Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `014_ADX_DMI_Trend_Pro_SK_v1_0.pine` (len lokálne). Vstup: +DI prekríži −DI nahor (nadol) a ADX(14) ≥ `threshold` = 25 (voliteľne rastúce ADX).
Filtre, stop, trailing, break-even a výstup pri strate trendu sú spoločné pre AOS 012–016 (`aossupertrend.trend`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aossupertrend.trend import TREND_CONSTRAINTS, InitSlT, TrailKindT, TrendFields

__all__ = ["AosAdxConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosAdxConfig(StrategyConfig, TrendFields):
    """Config AOS 014 ADX DMI Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKindT, "slMode": InitSlT}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**TREND_CONSTRAINTS, "diLen": (1, 500), "adxLen": (1, 500), "threshold": (0, 100)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    diLen: int = 14
    adxLen: int = 14
    threshold: float = 25.0
    rising: bool = False
    mode: TrailKindT = TrailKindT.CANDLES
    slMode: InitSlT = InitSlT.ATR

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
