"""AOS 027 Delta Divergence Proxy Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosdeltadiv/platforms/multicharts/AosDeltaDiv_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosDeltaDivSignal"]


class AosDeltaDivSignal(TradebotSignal):
    STRATEGY_KEY = "aosdeltadiv"
