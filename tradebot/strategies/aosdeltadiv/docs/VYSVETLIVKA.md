# AOS 027 Delta Divergence Proxy Pro 1.0

> V jednej vete: keď cena urobí nové minimum 20 sviečok, ale odhad delty z OHLCV je kladný (kupujúci prevládajú), vstúpi sa long so stopom za sviečku; short zrkadlovo.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Order Flow), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** low pod minimom 20 predošlých sviečok a delta = objem × (2·close − high − low) / rozsah > 0 → long; zrkadlovo short. Odhad z OHLCV, nie footprint.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
