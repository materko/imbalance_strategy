"""Config AOS 007 Donchian Momentum Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `007_Donchian_Momentum_Pro_SK_v1_0.pine` (len lokálne). Vstup: zavretie nad najvyšším high (pod najnižším low) predošlých `n` = 20 sviečok; filter tela zapnutý (telo ≥ 60 % rozsahu).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosDonchianConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosDonchianConfig(StrategyConfig, FrameFields):
    """Config AOS 007 Donchian Momentum Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 1000)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 20
    bodyOn: bool = True

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
