"""Freqtrade nacitava strategie z tohto adresara podla nazvu triedy.

Implementacia zije v `tradebot/strategies/onbiasorbnet/freqtrade.py` (logika `tradebot/strategies/onbiasorb`).
Tento subor je len ukazovatel - Freqtrade resolver berie len triedu, ktorej `__module__` sa zhoduje s nazvom TOHTO suboru.
"""

from tradebot.strategies.onbiasorbnet.freqtrade import OnBiasOrbNetStrategy as _OnBiasOrbNetStrategy


class OnBiasOrbNetStrategy(_OnBiasOrbNetStrategy):
    pass
