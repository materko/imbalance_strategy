"""Config AOS 058 Rest of Day Momentum Research 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `058_Rest_of_Day_Momentum_SK_v1_0.pine` (len lokálne). Vstup: výnos close 16:00 (predošlý deň) → close 15:30 NY > 0 → long, < 0 → short; výstup 16:00. Bez stopu (Pine).
Vstup v čase, výstup časom a voliteľné riziko sú spoločné pre AOS 057–062 (`aosfirsthalf.research`). Zdroj: Baltussen, Da, Lammers, Martens (2021), Hedging demand and market intraday momentum, JFE 142, 377–403."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosfirsthalf.research import RESEARCH_CONSTRAINTS, ResearchFields

__all__ = ["AosRestOfDayConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosRestOfDayConfig(StrategyConfig, ResearchFields):
    """Config AOS 058 Rest of Day Momentum Research 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RESEARCH_CONSTRAINTS, "threshold": (0, 100.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    threshold: float = 0.0            # Pine „Min. absolútny výnos (%)“


    def _problems(self) -> Iterable[str]:
        yield from self._research_problems()
