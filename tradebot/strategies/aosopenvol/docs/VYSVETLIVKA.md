# AOS 046 Opening Volatility Pro 1.0

> V jednej vete: keď sviečka s rozsahom nad 1,5 ATR zavrie nad rozsahom 9:30–9:45 New York (do 11:00), vstúpi sa long; pod ním short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Volatility), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** rozsah 9:30–9:45 NY; v čase 9:45–11:00 sviečka s rozsahom > 1,5 × ATR(14) prvý raz zavrie nad jeho high (pod low) → long (short).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
