"""AOS 042 NR4 Breakout Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosnr4/platforms/multicharts/AosNr4_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosNr4Signal"]


class AosNr4Signal(TradebotSignal):
    STRATEGY_KEY = "aosnr4"
