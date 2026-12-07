"""Freqtrade nacitava strategie z tohto adresara podla nazvu triedy.

Implementacia zije v `tradebot/strategies/ema821/freqtrade.py`. Tento subor je len ukazovatel — resolver berie
do uvahy len triedy, ktorych `__module__` sa zhoduje s nazvom TOHTO suboru, preto ten prazdny subclass.

Profil: TRADEBOT_PROFILE (default: mnq_databento_15m z tradebot/strategies/ema821/configs).
"""

from tradebot.strategies.ema821.freqtrade import Ema821Strategy as _Ema821Strategy


class Ema821Strategy(_Ema821Strategy):
    pass
