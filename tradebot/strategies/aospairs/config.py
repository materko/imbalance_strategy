"""Config AOS 040 Pairs Spread Signal Pro 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `040_Pairs_Spread_Signal_Pro_SK_v1_0.pine` (len lokálne). Vstup: z = Z-score log(close / referencia) za 30 sviečok; prekríži −2 nahor → long, +2 nadol → short. Obchoduje sa len graf, nie dvojnohý spread.
Filtre, stop, trailing a break-even sú spoločné pre AOS 007–011 (`aosdonchian.frame`)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosdonchian.frame import FRAME_CONSTRAINTS, FrameFields, InitSl, TrailKind

__all__ = ["AosPairsConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosPairsConfig(StrategyConfig, FrameFields):
    """Config AOS 040 Pairs Spread Signal Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": TrailKind, "slMode": InitSl}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**FRAME_CONSTRAINTS, "n": (2, 500), "m": (0.1, 20.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    refData: str = "es_databento"       # Pine `sym` (CME_MINI:ES1!); kľúč nástroja z `tradebot.core.types.INSTRUMENTS`
    n: int = 30
    m: float = 2.0
    bodyOn: bool = False

    def _problems(self) -> Iterable[str]:
        yield from self._frame_problems()
