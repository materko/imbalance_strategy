# AOS 020 Range Liquidity Sweep Pro 1.0

> V jednej vete: keď cena prepichne minimum rozsahu 20 sviečok aspoň o 2 ticky a zavrie späť dnu, vstúpi sa long s cieľom na strede rozsahu a stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 017–021 (12. 12. 2026, druh Mean Reversion), spoločný rámec v `aosbbrev/range.py`.

## Ako obchoduje

- **Vstup:** rozsah 20 predošlých sviečok širší než 2 × ATR: low aspoň 2 ticky pod jeho minimom, close späť nad ním a pod stredom → long; zrkadlovo short. Cieľ stred rozsahu.
- **Stop a cieľ:** podľa predvolieb Pine (`slMode` CANDLE, `tpMode` MID); trailing a break-even predvolene vypnuté.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
