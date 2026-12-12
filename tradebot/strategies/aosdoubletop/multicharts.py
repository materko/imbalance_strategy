"""AOS 025 Double Top Bottom Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosdoubletop/platforms/multicharts/AosDoubleTop_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosDoubleTopSignal"]


class AosDoubleTopSignal(TradebotSignal):
    STRATEGY_KEY = "aosdoubletop"
