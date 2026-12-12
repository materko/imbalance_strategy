"""Ladenie Naked POC & MSS — zatiaľ len čistý port bez ladenia."""

from __future__ import annotations

from typing import ClassVar

from ..hyperopt import StrategyHyperopt, Suggestion

__all__ = ["NakedPocHyperopt"]


class NakedPocHyperopt(StrategyHyperopt):
    NOTE: ClassVar[str] = "Čistý port Pine v2.0 SK používateľa (11. 12. 2026); nastavenia sú presne z jeho kódu."
    SUGGESTED: ClassVar[dict[str, Suggestion]] = {}
    AI_ADJUSTABLE = {"size": ("riskDollar", "riziko na obchod"), "tp": ("rr", "RR")}
    FEATURE_PARAMS: ClassVar[dict[str, str]] = {"rr_planned": "rr"}
    WARN: ClassVar[dict[str, str]] = {}
