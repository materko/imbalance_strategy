"""Config AOS 060 Overnight Reversal Research 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `060_Overnight_Reversal_SK_v1_0.pine` (len lokálne). Vstup: nočný výnos close 16:00 → close 9:30 NY < 0 → long, > 0 → short o 9:30; výstup 10:00. Bez stopu (Pine).
Vstup v čase, výstup časom a voliteľné riziko sú spoločné pre AOS 057–062 (`aosfirsthalf.research`). Zdroj: Iwanaga, Sakemoto (2026), Does overnight return predict the first half-hour return for U.S. market indices?."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosfirsthalf.research import RESEARCH_CONSTRAINTS, ResearchFields

__all__ = ["AosOvnRevConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosOvnRevConfig(StrategyConfig, ResearchFields):
    """Config AOS 060 Overnight Reversal Research 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RESEARCH_CONSTRAINTS, "threshold": (0, 100.0)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    threshold: float = 0.0            # Pine „Min. overnight výnos (%)“


    def _problems(self) -> Iterable[str]:
        yield from self._research_problems()
