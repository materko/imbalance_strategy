"""ORB 15/5 1.0 (C# jadro) vo Freqtrade — tie isté signály ako `Orb15Strategy`.

Shim pre resolver: `deploy/freqtrade/user_data/strategies/Orb15NetStrategy.py`.
"""

from __future__ import annotations

from ..orb15.freqtrade import Orb15Strategy

__all__ = ["Orb15NetStrategy"]


class Orb15NetStrategy(Orb15Strategy):
    STRATEGY_KEY = "orb15net"
    ENTRY_TAG_PREFIX = "orb15net:"

    timeframe = "5m"
