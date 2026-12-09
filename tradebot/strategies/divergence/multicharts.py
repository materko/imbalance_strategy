"""Divergenčná stratégia v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna pre PowerLanguage .NET Editor: `tradebot/strategies/divergence/platforms/multicharts/Divergence_Signal.py`.
Vyššie TF si engine skladá z barov grafu, takže na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["DivergenceSignal"]


class DivergenceSignal(TradebotSignal):
    STRATEGY_KEY = "divergence"
