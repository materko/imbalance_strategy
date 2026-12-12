# AOS 050 Overnight Gap Pro 1.0

> V jednej vete: keď prvá sviečka nového obchodného dňa otvorí aspoň 10 bodov pod predošlým close a je rastová, vstúpi sa long; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Gap), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** prvá sviečka obchodného dňa CME (18:00 NY): open − predošlý close < −`m` a rastová → long; > `m` a klesajúca → short. `m` v bodoch (ZAKLAD trhu).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
