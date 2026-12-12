"""Config AOS 016 Keltner Channel Trend Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `016_Keltner_Channel_Trend_Pro_SK_v1_0.pine` (len lokálne). Vstup: close prekríži horné pásmo Keltnera (EMA `kcLen` = 20 + `kcMult` = 2 × ATR 14) nahor → long, dolné nadol → short.
Filtre, stop, trailing, break-even a výstup pri strate trendu sú spoločné pre AOS 012–016 (`aossupertrend.trend`)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aossupertrend.trend import TREND_CONSTRAINTS, InitSlT, TrailKindT, TrendFields

__all__ = ["AosKeltnerConfig", "NativeMode", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class NativeMode(str, Enum):
    CENTER = "Stred EMA"
    BAND = "Opačné pásmo"


@dataclass
class AosKeltnerConfig(StrategyConfig, TrendFields):
    """Config AOS 016 Keltner Channel Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKindT, "slMode": InitSlT, "nativeMode": NativeMode}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**TREND_CONSTRAINTS, "kcLen": (1, 1000), "kcAtr": (1, 500), "kcMult": (0.1, 20.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    kcLen: int = 20
    kcAtr: int = 14
    kcMult: float = 2.0
    nativeMode: NativeMode = NativeMode.CENTER
    mode: TrailKindT = TrailKindT.INDICATOR
    slMode: InitSlT = InitSlT.INDICATOR

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
