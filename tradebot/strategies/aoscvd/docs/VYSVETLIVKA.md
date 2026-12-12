# AOS 030 CVD Proxy Pro 1.0

> V jednej vete: keď kumulatívna delta (odhad z OHLCV) prekríži svoju EMA 20 nahor, vstúpi sa long so stopom za sviečku; nadol short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Order Flow), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** CVD = súčet delty z OHLCV; prekríženie EMA(20) CVD nahor → long, nadol → short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
