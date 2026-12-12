# AOS 028 Stacked Imbalance Proxy Pro 1.0

> V jednej vete: keď majú 3 sviečky po sebe odhad delty nad 50 % objemu (kupujúci), vstúpi sa long so stopom za sviečku; short zrkadlovo.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Order Flow), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** podiel delta / objem > `m` = 0,5 na každej z posledných `k` = 3 sviečok → long; < −0,5 → short. Odhad z OHLCV.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
