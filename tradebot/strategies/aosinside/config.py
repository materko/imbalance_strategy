"""Config AOS 044 Inside Bar Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `044_Inside_Bar_Pro_SK_v1_0.pine` (len lokálne). Vstup: predošlá sviečka inside bar a close nad high materskej sviečky → long, pod jej low → short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosInsideConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosInsideConfig(StrategyConfig, FrameFields):
    """Config AOS 044 Inside Bar Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, }
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
