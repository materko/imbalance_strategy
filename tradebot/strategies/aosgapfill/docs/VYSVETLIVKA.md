# AOS 047 Opening Gap Fill Pro 1.0

> V jednej vete: keď trh otvorí RTH s gapom nadol aspoň 10 bodov a prvá sviečka je rastová, vstúpi sa long (vyplnenie gapu) so stopom za sviečku; gap nahor short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Gap), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** prvá sviečka RTH (9:30 NY): open − posledný close RTH < −`m` (gap nadol) a rastová → long; gap nahor a klesajúca → short. `m` v bodoch (ZAKLAD trhu).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
