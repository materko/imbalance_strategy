"""Config AOS 033 London Sweep Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `033_London_Sweep_Pro_SK_v1_0.pine` (len lokálne). Vstup: rozsah 0:00–8:00 Londýn; v čase 8:00–11:00 low pod jeho low a close späť nad ním → long; zrkadlovo short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosLondonConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosLondonConfig(StrategyConfig, FrameFields):
    """Config AOS 033 London Sweep Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "rngStart": (0, 2359), "rngEnd": (0, 2400), "tradeStart": (0, 2359), "tradeEnd": (0, 2400)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    rngStart: int = 0           # Pine `rng` (Londýn)
    rngEnd: int = 800
    tradeStart: int = 800         # Pine `trade`
    tradeEnd: int = 1100
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
