"""AOS 008 Opening Range Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosorb/platforms/multicharts/AosOrb_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosOrbSignal"]


class AosOrbSignal(TradebotSignal):
    STRATEGY_KEY = "aosorb"
