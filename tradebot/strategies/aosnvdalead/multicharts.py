"""AOS 039 NVDA Lead Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aosnvdalead/platforms/multicharts/AosNvdaLead_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosNvdaLeadSignal"]


class AosNvdaLeadSignal(TradebotSignal):
    STRATEGY_KEY = "aosnvdalead"
