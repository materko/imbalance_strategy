# AOS 033 London Sweep Pro 1.0

> V jednej vete: keď cena po otvorení Londýna (8:00–11:00) prerazí nočné minimum 0:00–8:00 a zavrie späť nad ním, vstúpi sa long; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Session & Time), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** rozsah 0:00–8:00 Londýn; v čase 8:00–11:00 low pod jeho low a close späť nad ním → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
