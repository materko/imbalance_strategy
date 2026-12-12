# AOS 037 NQ ES Relative Strength Pro 1.0

> V jednej vete: keď trh za 30 sviečok rastie o 0,2 % viac než referenčný (NQ proti ES) a sám rastie, vstúpi sa long so stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Intermarket); referenčný trh číta feeder `aosdonchian/ref.py`, spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** rozdiel ROC(30) grafu a referenčného trhu prekríži +0,2 % nahor a ROC grafu > 0 → long; −0,2 % nadol a ROC < 0 → short. Referencia ES (na ES grafe MNQ).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
