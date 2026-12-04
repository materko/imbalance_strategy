# NOA: `base_noa.json` / `base_noaes.json` z Mac mini proti `ZAKLAD_MNQ` / `ZAKLAD_ES` (4. 12. 2026)

*Podklad pre T6 `noa-clanok` pred krokom 3 (`tester/register/noa-clanok.md`, „## Zdroj“; POKRAČOVANIE §2.3).
Meral Inžinier B priamo na Mac mini (`~/IBS`, HEAD `866cf1383`), nič sa nespúšťalo ani neposielalo.*

## Čo sa porovnávalo

| súbor | `_strategy` | `_instrument` | `_timeframe` | `_timerange` | polia parametrov (bez `_`) |
|---|---|---|---|---|---|
| `.nightsearch/base_noa.json` (mimo gitu, 17. 10. 2026) | noa | mnq_databento | 5m | — | žiadne |
| `tradebot/strategies/noa/configs/ZAKLAD_MNQ.json` | noa | mnq_databento | 5m | 20190505-20220930 | žiadne |
| `tradebot/strategies/noanet/configs/ZAKLAD_MNQ.json` (profil behu T6) | noanet | mnq_databento | 5m | — | žiadne |
| `tradebot/strategies/noa/configs/mnq_databento_5m.json` (16. 10. 2026) | noa | mnq_databento | 5m | — | žiadne |
| `.nightsearch/base_noaes.json` (mimo gitu, 11. 11. 2026) | noaes | es_databento | 5m | — | žiadne |
| `tradebot/strategies/noaes/configs/ZAKLAD_ES.json` | noaes | es_databento | 5m | 20150101-20250903 | žiadne |
| `tradebot/strategies/noa/configs/ZAKLAD_ES.json`, `noanet/configs/ZAKLAD_ES.json` | noa / noanet | es_databento | 5m | (noa) 20150101-20250903 | žiadne |

`base_noa.json` je **bajtovo zhodný** s `noa/configs/mnq_databento_5m.json` (md5 `aae7144b…`). Žiadny zo súborov
nemá parameter, všetky teda dávajú predvolené hodnoty kódu (`noa/config.py`, jediný commit `ba5b5c371`, engine
odvtedy nezmenený; `NoaEsConfig` a `NoaNetConfig` polia a defaulty dedia).

## Meranie

Každý profil načítaný cez `tradebot.core.config.load_profile` (engine `freqtrade` aj `multicharts`), porovnaný
`dataclasses.asdict` pole po poli (35 polí):

| dvojica | rozdielne polia |
|---|---|
| base_noa ↔ noa ZAKLAD_MNQ | 0 |
| base_noa ↔ noanet ZAKLAD_MNQ | 0 |
| base_noa ↔ mnq_databento_5m | 0 |
| base_noaes ↔ noaes ZAKLAD_ES | 0 |
| base_noaes ↔ noa / noanet ZAKLAD_ES | 0 |
| base_noa ↔ base_noaes | 0 |

Rozdiely sú len v metadátach: `_title`, `_comment` a `_timerange` (ZAKLAD má obdobie L, base žiadne). Do konfigurácie
behu (`config_id` = kľúč, trh, TF, parametre) nevstupujú. Nástroj (`InstrumentSpec`) je v dvojiciach rovnaký
(MNQ: tick 0,25, bod 2 $, náklad 1,5 ticku; ES: tick 0,25, bod 50 $, náklad 1 tick).

Spoločná konfigurácia (predvolené hodnoty): `lookbackDays` 14, `volMult` 1,0, `gapAdjust` true, `checkEvery` 30,
`lastEntryMin` 360, `trailVwap` true, `hardStopPct` 1,0, `tradeDirection` Both, `maxTradesPerDay` 10, `weekdaysOnly`
true, `fixedQty` true, `qty` 1, `entryOrderType` market, `entryConfirm` none, filtre `spikeFilter`/`trendFilter`/
`volFilter` vypnuté, `riskDollar` 100, `leverage` 1.

## Poznámka (mimo pravidla porovnania)

Proti článku sa obe strany zhodne odchyľujú tým, čo hlavička už uvádza: 1 kontrakt namiesto veľkosti podľa
volatility a poistka `hardStopPct` 1 % (v článku nie je). Nie je to rozdiel medzi `base_noa.json` a `ZAKLAD_MNQ`,
takže pravidlo zrušenia sa ho netýka; hlavička ho zverejňuje v „## Zdroj“ (komentár profilu).

## Záver

`base_noa.json` sa od `ZAKLAD_MNQ` (noa aj noanet) **nelíši v žiadnom parametri**; `base_noaes.json` sa nelíši od
`ZAKLAD_ES`. Konfigurácia `noa-clanok` je teda tá, ktorú smernica T6 menuje „presne podľa článku“. `noa-clanok` sa
**neruší** a **krok 3 môže ísť** (rozhoduje C / používateľ; hlavička sa nemení).
