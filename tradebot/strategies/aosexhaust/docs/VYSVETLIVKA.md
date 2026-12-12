# AOS 024 Trend Exhaustion Pro 1.0

> V jednej vete: keď v klesajúcom trende sviečka s rozsahom nad 2 ATR urobí nové minimum a zavrie v hornej tretine, vstúpi sa long (obrat) so stopom za sviečku; short zrkadlovo.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Reversal), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** EMA(10) klesá, low pod minimom 10 sviečok, rozsah > 2 × ATR(14) predošlej sviečky a close v horných 30 % → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
