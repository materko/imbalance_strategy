"""AOS 029 Absorption Proxy Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosabsorb/platforms/multicharts/AosAbsorb_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosAbsorbSignal"]


class AosAbsorbSignal(TradebotSignal):
    STRATEGY_KEY = "aosabsorb"
