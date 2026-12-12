"""Config AOS 017 Bollinger Mean Reversion Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `017_Bollinger_Mean_Reversion_Pro_SK_v1_0.pine` (len lokálne). Vstup: low pod dolným pásmom BB(20, 2), close späť nad ním a pod SMA → long; zrkadlovo short. Cieľ SMA 20 (fixuje sa pri vstupe).
Filtre, stop, cieľ, trailing a výstupy sú spoločné pre AOS 017–021 (`aosbbrev.range`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosbbrev.range import RANGE_CONSTRAINTS, RangeFields, RSl, RTp, RTrail

__all__ = ["AosBbRevConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosBbRevConfig(StrategyConfig, RangeFields):
    """Config AOS 017 Bollinger Mean Reversion Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"trail": RTrail, "slMode": RSl, "tpMode": RTp}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RANGE_CONSTRAINTS, "n": (2, 1000), "k": (0.1, 20.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 20
    k: float = 2.0
    slMode: RSl = RSl.CANDLE
    tpMode: RTp = RTp.MID

    def _problems(self) -> Iterable[str]:
        yield from self._range_problems()
