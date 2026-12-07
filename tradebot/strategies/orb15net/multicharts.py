"""ORB 15/5 1.0 (C# jadro) v MultiCharts — študia nad generickým `TradebotSignal`."""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["Orb15NetSignal"]


class Orb15NetSignal(TradebotSignal):
    STRATEGY_KEY = "orb15net"
