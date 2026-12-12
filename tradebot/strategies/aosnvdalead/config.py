"""Config AOS 039 NVDA Lead Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `039_NVDA_Lead_Pro_SK_v1_0.pine` (len lokálne). Vstup: ROC(30) NVDA prekríži +0,5 % nahor a ROC grafu > 0 → long; −0,5 % nadol a ROC grafu < 0 → short. NVDA len RTH (IBKR).
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosNvdaLeadConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosNvdaLeadConfig(StrategyConfig, FrameFields):
    """Config AOS 039 NVDA Lead Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 500), "m": (0.01, 50.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    refData: str = "nvda_ibkr"       # Pine `sym` (NASDAQ:NVDA); kľúč nástroja z `tradebot.core.types.INSTRUMENTS`
    n: int = 30
    m: float = 0.5
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
