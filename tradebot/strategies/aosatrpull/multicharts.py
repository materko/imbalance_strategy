"""AOS 054 ATR Pullback Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosatrpull/platforms/multicharts/AosAtrPull_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosAtrPullSignal"]


class AosAtrPullSignal(TradebotSignal):
    STRATEGY_KEY = "aosatrpull"
