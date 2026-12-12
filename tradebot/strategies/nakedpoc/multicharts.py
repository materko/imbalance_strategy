"""Naked POC & MSS v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna pre PowerLanguage .NET Editor: `tradebot/strategies/nakedpoc/platforms/multicharts/NakedPoc_Signal.py`.
Profil sa počíta z barov grafu, na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["NakedPocSignal"]


class NakedPocSignal(TradebotSignal):
    STRATEGY_KEY = "nakedpoc"
