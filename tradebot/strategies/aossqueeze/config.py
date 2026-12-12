"""Config AOS 009 Volatility Squeeze Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `009_Volatility_Squeeze_Pro_SK_v1_0.pine` (len lokálne). Vstup: squeeze = BB(20, 2) vnútri KC(EMA 20 ± 1,5 × ATR 20); do `window` = 5 sviečok po jeho konci (nie počas neho) close prekríži horné (dolné) pásmo BB.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosSqueezeConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosSqueezeConfig(StrategyConfig, FrameFields):
    """Config AOS 009 Volatility Squeeze Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 1000), "bbMult": (0.1, 20.0), "kcMult": (0.1, 20.0), "window": (1, 500)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 20
    bbMult: float = 2.0
    kcMult: float = 1.5
    window: int = 5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
