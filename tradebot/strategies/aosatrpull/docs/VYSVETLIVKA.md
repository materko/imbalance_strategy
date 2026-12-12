# AOS 054 ATR Pullback Pro 1.0

> V jednej vete: keď pri stúpajúcej EMA 50 cena klesne 1 ATR pod ňu a zavrie späť nad touto úrovňou, vstúpi sa long so stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Pullback), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** EMA(50) stúpa, low siahne na EMA − 1 × ATR(14) a close nad ňou → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
