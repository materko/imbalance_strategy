# AOS 025 Double Top Bottom Pro 1.0

> V jednej vete: keď sa potvrdí druhé dno do 0,5 ATR od predošlého a cena je nad close spred 5 sviečok, vstúpi sa long so stopom za sviečku; dvojitý vrchol zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Reversal), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** potvrdený pivot low (5 / 5) do `tol` = 0,5 × ATR(14) od predošlého pivotu low a close nad close spred `k` sviečok → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
