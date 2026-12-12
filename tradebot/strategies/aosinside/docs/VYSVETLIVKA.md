# AOS 044 Inside Bar Pro 1.0

> V jednej vete: keď je predošlá sviečka vnútri tej pred ňou (inside bar) a cena zavrie nad materskou sviečkou, vstúpi sa long so stopom za sviečku; pod ňou short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Volatility), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** predošlá sviečka inside bar a close nad high materskej sviečky → long, pod jej low → short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
