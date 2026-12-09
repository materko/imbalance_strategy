"""Freqtrade s registrovanou burzou **Tester** — inak presne to isté CLI.

    python -m tester.ftrun backtesting --config deploy/freqtrade/config.tester.json …
    python -m tester.ftrun hyperopt --hyperopt-loss IBSEdgeLoss …

### Načo to je
Burzu treba do ccxt a do Freqtradu dopísať **skôr**, než sa Freqtrade rozbehne — exchange
vzniká ešte pred načítaním stratégie, takže z nej sa registrovať nedá. Tento modul je preto
tenký obal: zaregistruje burzu (`tester.ftexchange.register`) a odovzdá riadenie
`freqtrade.main`. Všetky argumenty aj návratový kód sú Freqtradove.

Pred štartom obnoví shimy stratégií v `user_data/strategies/` z registry (`tradebot.adapters.freqtrade.shims`):
resolver Freqtradu chce súbor `<Trieda>.py` za každú stratégiu a tie sa už necommitujú.

Beh cez skutočnú burzu (sťahovanie dát, kontrola parity) sa nemení — vtedy sa Freqtrade
spúšťa priamo a config ukazuje na `binance`.
"""

from __future__ import annotations

import sys

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    from freqtrade.main import main as freqtrade_main

    from tradebot.adapters.freqtrade.shims import ensure

    from .ftexchange import register

    try:
        ensure()
    except OSError as exc:   # user_data len na čítanie: Freqtrade povie sám, keď shim naozaj chýba
        print(f"tester.ftrun: shimy stratégií sa nepodarilo obnoviť ({exc})", file=sys.stderr)
    register()
    args = list(argv) if argv is not None else sys.argv[1:]
    return freqtrade_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
