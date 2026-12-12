"""Config AOS 015 Parabolic SAR Trend Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `015_Parabolic_SAR_Trend_Pro_SK_v1_0.pine` (len lokálne). Vstup: close prekríži Parabolic SAR (0,02 / 0,02 / 0,2) nahor → long, nadol → short.
Filtre, stop, trailing, break-even a výstup pri strate trendu sú spoločné pre AOS 012–016 (`aossupertrend.trend`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aossupertrend.trend import TREND_CONSTRAINTS, InitSlT, TrailKindT, TrendFields

__all__ = ["AosSarConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosSarConfig(StrategyConfig, TrendFields):
    """Config AOS 015 Parabolic SAR Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKindT, "slMode": InitSlT}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**TREND_CONSTRAINTS, "start": (0.001, 1.0), "inc": (0.001, 1.0), "maximum": (0.001, 1.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    start: float = 0.02
    inc: float = 0.02
    maximum: float = 0.2
    mode: TrailKindT = TrailKindT.INDICATOR
    slMode: InitSlT = InitSlT.INDICATOR

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
