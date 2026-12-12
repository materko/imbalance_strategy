"""Config AOS 021 ZScore Mean Reversion Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `021_ZScore_Mean_Reversion_Pro_SK_v1_0.pine` (len lokálne). Vstup: Z = (close − SMA 50) / odchýlka prekríži −2 nahor → long, +2 nadol → short; stop SMA ∓ 3,5 odchýlky; výstup trhom pri Z ≥ 0 (≤ 0).
Filtre, stop, cieľ, trailing a výstupy sú spoločné pre AOS 017–021 (`aosbbrev.range`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosbbrev.range import RANGE_CONSTRAINTS, RangeFields, RSl, RTp, RTrail

__all__ = ["AosZScoreConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosZScoreConfig(StrategyConfig, RangeFields):
    """Config AOS 021 ZScore Mean Reversion Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"trail": RTrail, "slMode": RSl, "tpMode": RTp}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RANGE_CONSTRAINTS, "n": (2, 1000), "k": (0.1, 20.0), "zk": (0.1, 20.0), "ze": (0, 1.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    n: int = 50
    k: float = 2.0
    zk: float = 3.5
    ze: float = 0.0
    slMode: RSl = RSl.MODEL
    tpMode: RTp = RTp.SIGNAL

    def _problems(self) -> Iterable[str]:
        yield from self._range_problems()
