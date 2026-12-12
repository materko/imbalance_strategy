# AOS 034 NY Reversal Pro 1.0

> V jednej vete: keď cena po prvej hodine New Yorku (10:30–12:00) prerazí jej minimum a zavrie späť nad ním, vstúpi sa long; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Session & Time), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** rozsah 9:30–10:30 NY; v čase 10:30–12:00 low pod jeho low a close späť nad ním → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
