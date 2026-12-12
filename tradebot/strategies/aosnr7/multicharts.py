"""AOS 043 NR7 Breakout Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosnr7/platforms/multicharts/AosNr7_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosNr7Signal"]


class AosNr7Signal(TradebotSignal):
    STRATEGY_KEY = "aosnr7"
