"""Config AOS 062 Time Series Momentum Research 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `062_Time_Series_Momentum_SK_v1_0.pine` (len lokálne). Vstup: znamienko výnosu za 12 dokončených mesiacov (D1, mesačné prehodnotenie): > 0 → long, < 0 → short; pri zmene smeru výstup prvý denný close, vstup nasledujúci. Bez stopu (Pine).
Vstup v čase, výstup časom a voliteľné riziko sú spoločné pre AOS 057–062 (`aosfirsthalf.research`). Zdroj: Moskowitz, Ooi, Pedersen (2012), Time series momentum, JFE 104, 228–250."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosfirsthalf.research import RESEARCH_CONSTRAINTS, ResearchFields

__all__ = ["AosTsMomConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosTsMomConfig(StrategyConfig, ResearchFields):
    """Config AOS 062 Time Series Momentum Research 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RESEARCH_CONSTRAINTS, "months": (1, 120)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    months: int = 12


    def _problems(self) -> Iterable[str]:
        yield from self._research_problems()
