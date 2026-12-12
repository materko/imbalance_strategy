"""AOS 036 Power Hour Pro 1.0 v MultiCharts — študia nad generickým `TradebotSignal`.

Šablóna: `tradebot/strategies/aospowerhour/platforms/multicharts/AosPowerHour_Signal.py`. Na grafe stačí Data1.
"""

from __future__ import annotations

from tradebot.adapters.multicharts.signal import TradebotSignal

__all__ = ["AosPowerHourSignal"]


class AosPowerHourSignal(TradebotSignal):
    STRATEGY_KEY = "aospowerhour"
