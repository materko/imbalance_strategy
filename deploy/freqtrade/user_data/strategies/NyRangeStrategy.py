"""Freqtrade nacitava strategie z tohto adresara podla nazvu triedy.

Implementacia zije v `tradebot/strategies/nyrange/freqtrade.py`. Tento subor je len ukazovatel — resolver berie
do uvahy len triedy, ktorych `__module__` sa zhoduje s nazvom TOHTO suboru, preto ten prazdny subclass.

Profil: TRADEBOT_PROFILE (default: mnq_databento_1m z tradebot/strategies/nyrange/configs).
"""

from tradebot.strategies.nyrange.freqtrade import NyRangeStrategy as _NyRangeStrategy


class NyRangeStrategy(_NyRangeStrategy):
    pass
