"""AOS 016 Keltner Channel Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aoskeltner/platforms/multicharts/AosKeltner_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosKeltnerSignal"]


class AosKeltnerSignal(TradebotSignal):
    STRATEGY_KEY = "aoskeltner"
