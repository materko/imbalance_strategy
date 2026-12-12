"""Config AOS 046 Opening Volatility Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `046_Opening_Volatility_Pro_SK_v1_0.pine` (len lokálne). Vstup: rozsah 9:30–9:45 NY; v čase 9:45–11:00 sviečka s rozsahom > 1,5 × ATR(14) prvý raz zavrie nad jeho high (pod low) → long (short).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosOpenVolConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosOpenVolConfig(StrategyConfig, FrameFields):
    """Config AOS 046 Opening Volatility Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "rngStart": (0, 2359), "rngEnd": (0, 2400), "tradeStart": (0, 2359), "tradeEnd": (0, 2400), "m": (0.1, 20.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    rngStart: int = 930           # Pine `rng` (New York)
    rngEnd: int = 945
    tradeStart: int = 945         # Pine `trade`
    tradeEnd: int = 1100
    m: float = 1.5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
