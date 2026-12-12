"""Config AOS 019 VWAP Deviation Mean Reversion Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `019_VWAP_Deviation_Mean_Reversion_Pro_SK_v1_0.pine` (len lokálne). Vstup: denný VWAP (hlc3) s pásmami ± 2 odchýlky: low pod dolným, close späť nad ním a pod VWAP → long; zrkadlovo short. Stop VWAP ∓ 3 odchýlky, cieľ VWAP.
Filtre, stop, cieľ, trailing a výstupy sú spoločné pre AOS 017–021 (`aosbbrev.range`)."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosbbrev.range import RANGE_CONSTRAINTS, RangeFields, RSl, RTp, RTrail

__all__ = ["AosVwapDevConfig", "VAnchor", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class VAnchor(str, Enum):
    D = "D"
    W = "W"


@dataclass
class AosVwapDevConfig(StrategyConfig, RangeFields):
    """Config AOS 019 VWAP Deviation Mean Reversion Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"trail": RTrail, "slMode": RSl, "tpMode": RTp, "anchor": VAnchor}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RANGE_CONSTRAINTS, "k": (0.1, 20.0), "sk": (0.1, 20.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    anchor: VAnchor = VAnchor.D
    k: float = 2.0
    sk: float = 3.0
    slMode: RSl = RSl.MODEL
    tpMode: RTp = RTp.MID

    def _problems(self) -> Iterable[str]:
        yield from self._range_problems()
