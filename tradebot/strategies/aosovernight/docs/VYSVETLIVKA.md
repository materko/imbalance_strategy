# AOS 035 Overnight Drift Pro 1.0

> V jednej vete: na prvej sviečke okna 18:00–20:00 New York sa vstúpi v smere ceny proti EMA 20 (nad ňou long, pod ňou short) so stopom za sviečku.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Session & Time), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** prvá sviečka okna 18:00–20:00 NY: close nad EMA(20) → long, pod ňou → short. Obchodné hodiny portu sú predvolene vypnuté (Pine README).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
