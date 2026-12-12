"""AOS 024 Trend Exhaustion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosexhaust/platforms/multicharts/AosExhaust_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosExhaustSignal"]


class AosExhaustSignal(TradebotSignal):
    STRATEGY_KEY = "aosexhaust"
