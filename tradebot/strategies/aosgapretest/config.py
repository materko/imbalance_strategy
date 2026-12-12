"""Config AOS 051 Gap Retest Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `051_Gap_Retest_Pro_SK_v1_0.pine` (len lokálne). Vstup: RTH s gapom nahor > `m`: low siahne na open prvej sviečky RTH a close (aj predošlý) nad ním → long; gap nadol zrkadlovo. `m` v bodoch (ZAKLAD trhu).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosGapRetestConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosGapRetestConfig(StrategyConfig, FrameFields):
    """Config AOS 051 Gap Retest Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "m": (0, 1e9)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    m: float = 10.0                   # Pine „Min. gap body“ v bodoch (MNQ); ZAKLAD iných trhov pomerom ceny
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
