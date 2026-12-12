"""Config AOS 037 NQ ES Relative Strength Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `037_NQ_ES_Relative_Strength_Pro_SK_v1_0.pine` (len lokálne). Vstup: rozdiel ROC(30) grafu a referenčného trhu prekríži +0,2 % nahor a ROC grafu > 0 → long; −0,2 % nadol a ROC < 0 → short. Referencia ES (na ES grafe MNQ).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosRelStrConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosRelStrConfig(StrategyConfig, FrameFields):
    """Config AOS 037 NQ ES Relative Strength Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 500), "m": (0.01, 50.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    refData: str = "es_databento"       # Pine `sym` (CME_MINI:ES1!); kľúč nástroja z `tradebot.core.types.INSTRUMENTS`
    n: int = 30
    m: float = 0.2
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
