# AOS 026 Engulfing Reversal Pro 1.0

> V jednej vete: keď rastová sviečka pohltí predošlú klesajúcu, ktorá zavrela pod EMA 20, vstúpi sa long so stopom za sviečku; short zrkadlovo.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Reversal), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** býčia pohlcujúca sviečka (open ≤ predošlý close, close ≥ predošlý open) po klesajúcej sviečke pod EMA(20) → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
