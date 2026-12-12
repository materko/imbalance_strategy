"""Config AOS 045 ATR Expansion Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `045_ATR_Expansion_Pro_SK_v1_0.pine` (len lokálne). Vstup: rozsah > 1,5 × ATR(14) predošlej sviečky a close nad predošlým high → long, pod predošlým low → short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosAtrExpConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosAtrExpConfig(StrategyConfig, FrameFields):
    """Config AOS 045 ATR Expansion Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 500), "m": (1.0, 20.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 14
    m: float = 1.5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
