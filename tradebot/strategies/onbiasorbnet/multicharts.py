"""Overnight Bias ORB (C# jadro) v MultiCharts — študia nad generickým `TradebotSignal`."""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["OnBiasOrbNetSignal"]


class OnBiasOrbNetSignal(TradebotSignal):
    STRATEGY_KEY = "onbiasorbnet"
