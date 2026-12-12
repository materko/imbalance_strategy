# AOS 051 Gap Retest Pro 1.0

> V jednej vete: pri gape nahor aspoň 10 bodov sa počas RTH čaká na návrat k otváracej cene; keď sviečka na ňu siahne a zavrie nad ňou, vstúpi sa long; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Gap), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** RTH s gapom nahor > `m`: low siahne na open prvej sviečky RTH a close (aj predošlý) nad ním → long; gap nadol zrkadlovo. `m` v bodoch (ZAKLAD trhu).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
