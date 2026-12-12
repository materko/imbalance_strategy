"""Config AOS 010 Volume Momentum Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `010_Volume_Momentum_Pro_SK_v1_0.pine` (len lokálne). Vstup: objem ≥ `mult` = 2 × SMA objemu `n` = 20 predošlých sviečok, rastová sviečka → long, klesajúca → short; filter tela zapnutý (telo ≥ 60 % rozsahu).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosVolumeConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosVolumeConfig(StrategyConfig, FrameFields):
    """Config AOS 010 Volume Momentum Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 1000), "mult": (0.1, 50.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 20
    mult: float = 2.0
    bodyOn: bool = True

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
