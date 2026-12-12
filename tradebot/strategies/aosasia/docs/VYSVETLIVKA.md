# AOS 032 Asia Range Pro 1.0

> V jednej vete: keď cena ráno (6:00–11:00 Londýn) zavrie nad ázijským rozsahom 0:00–6:00, vstúpi sa long so stopom za sviečku; pod ním short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Session & Time), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** rozsah 0:00–6:00 Londýn; v čase 6:00–11:00 prvé zavretie nad jeho high (pod low) → long (short).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
