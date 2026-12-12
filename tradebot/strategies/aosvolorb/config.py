"""Config AOS 061 Volatility ORB Research 1.0 (katalóg AOS 12. 12. 2026).

Pine predloha `061_Volatility_ORB_SK_v1_0.pine` (len lokálne). Vstup: prah = open sviečky 9:30 NY × exp(±k·σ), σ = odchýlka denných log výnosov 20 dní (do včera); prvé zavretie za prahom 9:30–16:00 → vstup, jeden obchod za deň, výstup 16:00. Bez stopu (Pine).
Vstup v čase, výstup časom a voliteľné riziko sú spoločné pre AOS 057–062 (`aosfirsthalf.research`). Zdroj: Lundström (2017), Day trading returns across volatility states; Holmberg, Lönnbark, Lundström, ORB."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosfirsthalf.research import RESEARCH_CONSTRAINTS, ResearchFields

__all__ = ["AosVolOrbConfig", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


@dataclass
class AosVolOrbConfig(StrategyConfig, ResearchFields):
    """Config AOS 061 Volatility ORB Research 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = {**RESEARCH_CONSTRAINTS, "len": (5, 500), "k": (0.1, 20.0), "pct": (0, 100)}
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar", "useSession"})

    len: int = 20
    k: float = 1.0
    filter: bool = False
    pct: float = 70.0


    def _problems(self) -> Iterable[str]:
        yield from self._research_problems()
