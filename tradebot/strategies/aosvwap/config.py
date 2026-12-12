"""Config AOS 004 VWAP Trend Pro 1.0 — modely A–D ako AOS 003, čiary sú ukotvené VWAP (katalóg AOS 11. 12. 2026).

Pine predloha `VWAP_Trend_Pro_SK_v1_0.pine` (len lokálne). VWAP 1 a 2 z `hlc3`, reset na začiatku obchodného dňa
(18:00 New York, ako TradingView `timeframe.change("1D")` na CME futures), týždňa alebo mesiaca."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import ClassVar, Iterable

from tradebot.core.config import StrategyConfig
from tradebot.core.types import SizeUnit

from ..aosema.config import TREND_CONSTRAINTS, AosTrendFields, Combine, SlMode

__all__ = ["AosVwapConfig", "Anchor", "CONFIG_DIR"]

CONFIG_DIR = Path(__file__).resolve().parent / "configs"


class Anchor(str, Enum):
    DAY = "Denný"
    WEEK = "Týždenný"
    MONTH = "Mesačný"


@dataclass
class AosVwapConfig(StrategyConfig, AosTrendFields):
    """Config AOS 004 VWAP Trend Pro 1.0."""

    SIZE_FIELDS: ClassVar[dict[str, SizeUnit]] = {}
    ENUM_FIELDS: ClassVar[dict[str, type]] = {"mode": Combine, "slMode": SlMode, "anchor1": Anchor, "anchor2": Anchor}
    CONSTRAINTS: ClassVar[dict[str, tuple[float, float]]] = dict(TREND_CONSTRAINTS)
    PORT_ONLY_FIELDS: ClassVar[frozenset[str]] = frozenset({"leverage", "riskDollar"})

    anchor1: Anchor = Anchor.DAY
    anchor2: Anchor = Anchor.WEEK

    def _problems(self) -> Iterable[str]:
        yield from self._trend_problems()
        if self.d and Anchor(self.anchor1) is Anchor(self.anchor2):
            yield "model D potrebuje dve rôzne ukotvenia VWAP"
