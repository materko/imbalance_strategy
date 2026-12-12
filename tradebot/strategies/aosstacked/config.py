"""Config AOS 028 Stacked Imbalance Proxy Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `028_Stacked_Imbalance_Proxy_Pro_SK_v1_0.pine` (len lokálne). Vstup: podiel delta / objem > `m` = 0,5 na každej z posledných `k` = 3 sviečok → long; < −0,5 → short. Odhad z OHLCV.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosStackedConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosStackedConfig(StrategyConfig, FrameFields):
    """Config AOS 028 Stacked Imbalance Proxy Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "k": (1, 50), "m": (0.0, 1.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    k: int = 3
    m: float = 0.5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
