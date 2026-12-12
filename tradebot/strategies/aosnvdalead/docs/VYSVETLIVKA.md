# AOS 039 NVDA Lead Pro 1.0

> V jednej vete: keď NVDA za 30 sviečok prekročí rast 0,5 % a trh sám rastie, vstúpi sa long (NVDA ťahá Nasdaq) so stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Intermarket); referenčný trh číta feeder `aosdonchian/ref.py`, spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** ROC(30) NVDA prekríži +0,5 % nahor a ROC grafu > 0 → long; −0,5 % nadol a ROC grafu < 0 → short. NVDA len RTH (IBKR).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
