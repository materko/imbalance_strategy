# AOS 031 Volume Exhaustion Pro 1.0

> V jednej vete: keď po klesajúcej sviečke s 2× priemerným objemom príde sviečka s nízkym objemom, ktorá zavrie nad jej maximom, vstúpi sa long; short zrkadlovo.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Order Flow), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** predošlá sviečka klesajúca s objemom > 2 × priemer, aktuálna zavrie nad jej high s objemom pod priemerom → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
