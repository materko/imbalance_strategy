"""AOS 033 London Sweep Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aoslondon/platforms/multicharts/AosLondon_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosLondonSignal"]


class AosLondonSignal(TradebotSignal):
    STRATEGY_KEY = "aoslondon"
