# AOS 017 Bollinger Mean Reversion Pro 1.0

> V jednej vete: keď cena prepichne dolné Bollingerovo pásmo a zavrie späť nad ním (pod priemerom), vstúpi sa long s cieľom na priemere a stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 017–021 (12. 12. 2026, druh Mean Reversion), spoločný rámec v `aosbbrev/range.py`.

## Ako obchoduje

- **Vstup:** low pod dolným pásmom BB(20, 2), close späť nad ním a pod SMA → long; zrkadlovo short. Cieľ SMA 20 (fixuje sa pri vstupe).
- **Stop a cieľ:** podľa predvolieb Pine (`slMode` CANDLE, `tpMode` MID); trailing a break-even predvolene vypnuté.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
