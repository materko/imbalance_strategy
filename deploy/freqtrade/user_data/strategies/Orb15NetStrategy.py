"""Freqtrade nacitava strategie z tohto adresara podla nazvu triedy.

Implementacia zije v `tradebot/strategies/orb15net/freqtrade.py` (logika `tradebot/strategies/orb15`).
Tento subor je len ukazovatel - Freqtrade resolver berie len triedu, ktorej `__module__` sa zhoduje s nazvom TOHTO suboru.
"""

from tradebot.strategies.orb15net.freqtrade import Orb15NetStrategy as _Orb15NetStrategy


class Orb15NetStrategy(_Orb15NetStrategy):
    pass
