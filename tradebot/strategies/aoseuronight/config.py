"""Config AOS 059 European Overnight Drift Research 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `059_European_Overnight_Drift_SK_v1_0.pine` (len lokálne). Vstup: long na zavretí sviečky končiacej 2:00 NY, výstup 3:00. Len long, bez stopu (Pine).
Vstup v čase, výstup časom a voliteľné riziko sú spoločné pre AOS 057–062 (`aosfirsthalf.research`). Zdroj: Boyarchenko, Larsen, Whelan (2021), The Overnight Drift in U.S. Equity Returns (NY Fed); aktualizácia 2026."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosfirsthalf.research import RESEARCH_CONSTRAINTS, ResearchFields

__all__ = ["AosEuroNightConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosEuroNightConfig(StrategyConfig, ResearchFields):
    """Config AOS 059 European Overnight Drift Research 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RESEARCH_CONSTRAINTS, }
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})



    allowS: bool = False              # Pine 059 short nemá (shortSignal = false)

    def _problems(self) -> Iterable[str]:
        yield from self._research_problems()
