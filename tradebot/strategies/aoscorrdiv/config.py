"""Config AOS 041 Correlation Divergence Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `041_Correlation_Divergence_Pro_SK_v1_0.pine` (len lokálne). Vstup: korelácia zmien grafu a referencie za 30 sviečok (predošlý bar) > 0,5, ROC(30) grafu < 0 a ROC(30) referencie prekríži 0 nahor → long; zrkadlovo short.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosCorrDivConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosCorrDivConfig(StrategyConfig, FrameFields):
    """Config AOS 041 Correlation Divergence Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 500), "m": (-1.0, 1.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    refData: str = "es_databento"       # Pine `sym` (CME_MINI:ES1!); kľúč nástroja z `tradebot.core.types.INSTRUMENTS`
    n: int = 30
    m: float = 0.5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
