"""AOS 045 ATR Expansion Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosatrexp/platforms/multicharts/AosAtrExp_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosAtrExpSignal"]


class AosAtrExpSignal(TradebotSignal):
    STRATEGY_KEY = "aosatrexp"
