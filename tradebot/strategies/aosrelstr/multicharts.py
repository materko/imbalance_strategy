"""AOS 037 NQ ES Relative Strength Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosrelstr/platforms/multicharts/AosRelStr_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosRelStrSignal"]


class AosRelStrSignal(TradebotSignal):
    STRATEGY_KEY = "aosrelstr"
