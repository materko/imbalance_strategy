# AOS 052 Fibonacci Pullback Pro 1.0

> V jednej vete: keď pri stúpajúcej EMA 30 cena siahne na 61,8 % retracement rozsahu 30 sviečok a zavrie nad ním, vstúpi sa long so stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Pullback), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** EMA(30) stúpa, low siahne na high − 0,618 × (high − low) predošlých 30 sviečok a close nad ním → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
