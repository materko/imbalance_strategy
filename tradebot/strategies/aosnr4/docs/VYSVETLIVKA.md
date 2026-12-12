# AOS 042 NR4 Breakout Pro 1.0

> V jednej vete: keď má predošlá sviečka najmenší rozsah zo 4 posledných a cena zavrie nad jej maximom, vstúpi sa long so stopom za sviečku; pod minimom short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Volatility), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** predošlá sviečka NR4 (najmenší rozsah zo `n` = 4) a close nad jej high → long, pod low → short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
