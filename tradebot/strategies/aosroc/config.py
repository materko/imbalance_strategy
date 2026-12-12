"""Config AOS 011 ROC Momentum Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `011_ROC_Momentum_Pro_SK_v1_0.pine` (len lokálne). Vstup: ROC(`n` = 10) = zmena close v % proti close pred `n` sviečkami; prekríženie nad `threshold` = 0,2 % → long, pod −0,2 % → short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosRocConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosRocConfig(StrategyConfig, FrameFields):
    """Config AOS 011 ROC Momentum Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (1, 1000), "threshold": (0.01, 100.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 10
    threshold: float = 0.2
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
