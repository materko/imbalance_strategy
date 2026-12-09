"""ORB GAP & GO 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/orbgap/platforms/multicharts/OrbGap_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["OrbGapSignal"]


class OrbGapSignal(TradebotSignal):
    STRATEGY_KEY = "orbgap"
