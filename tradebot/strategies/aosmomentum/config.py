"""Config AOS 006 Momentum Candle Trailing Pro 1.0 (katalóg AOS 11. 12. 2026).

Pine predloha `Momentum_Candle_Trailing_Pro_SK_v1_0.pine` (len lokálne): vstup na silnej sviečke — telo aspoň
`bodyMin` % rozsahu, rozsah aspoň `atrMult` × ATR predošlého baru, close v krajných `closePct` % rozsahu;
stop a sviečkový trailing ako AOS 005 (`aoscandle`), predvolene posun po **každej** sviečke."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aoscandle.config import CANDLE_CONSTRAINTS, CandleFields, TrailMode

__all__ = ["AosMomentumConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosMomentumConfig(StrategyConfig, CandleFields):
    """Config AOS 006 Momentum Candle Trailing Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"trailMode": TrailMode}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {
        **CANDLE_CONSTRAINTS, "bodyMin": (0, 100), "atrLen": (1, 200), "atrMult": (0.1, 20.0), "closePct": (0, 100)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar"})

    useBody: bool = True
    bodyMin: float = 70.0
    useATR: bool = True
    atrLen: int = 14
    atrMult: float = 1.5
    useClose: bool = True
    closePct: float = 20.0
    trailMode: TrailMode = TrailMode.EVERY

    def _problems(self) -> Iterable[str]:
        yield from self._candle_problems()
