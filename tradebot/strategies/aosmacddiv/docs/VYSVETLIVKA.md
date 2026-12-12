# AOS 023 MACD Divergence Pro 1.0

> V jednej vete: keď cena urobí nižšie dno, ale MACD vyššie (býčia divergencia na potvrdenom pivote), vstúpi sa long so stopom za sviečku a trailingom za sviečky; short zrkadlovo.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Reversal), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** potvrdený pivot low nižší než predošlý a MACD (12, 26) na ňom vyššie než na predošlom → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
