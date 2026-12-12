"""Config AOS 029 Absorption Proxy Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `029_Absorption_Proxy_Pro_SK_v1_0.pine` (len lokálne). Vstup: objem > 2 × SMA(20) predošlých, low pod minimom 20 sviečok, rastová sviečka a delta > 0 → long; zrkadlovo short. Odhad z OHLCV.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosAbsorbConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosAbsorbConfig(StrategyConfig, FrameFields):
    """Config AOS 029 Absorption Proxy Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 500), "m": (0.1, 50.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 20
    m: float = 2.0
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
