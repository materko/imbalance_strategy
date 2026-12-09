"""EMA 8 / 21 CROSS 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/ema821/platforms/multicharts/Ema821_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["Ema821Signal"]


class Ema821Signal(TradebotSignal):
    STRATEGY_KEY = "ema821"
