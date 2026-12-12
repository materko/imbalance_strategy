"""AOS 014 ADX DMI Trend Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosadx/platforms/multicharts/AosAdx_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosAdxSignal"]


class AosAdxSignal(TradebotSignal):
    STRATEGY_KEY = "aosadx"
