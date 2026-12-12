# AOS 019 VWAP Deviation Mean Reversion Pro 1.0

> V jednej vete: keď cena prepichne pásmo 2 odchýlky pod denným VWAP a zavrie späť nad ním, vstúpi sa long s cieľom na VWAP a stopom 3 odchýlky pod VWAP; zrkadlovo short.

Stratégia z katalógu AOS 017–021 (12. 12. 2026, druh Mean Reversion), spoločný rámec v `aosbbrev/range.py`.

## Ako obchoduje

- **Vstup:** denný VWAP (hlc3) s pásmami ± 2 odchýlky: low pod dolným, close späť nad ním a pod VWAP → long; zrkadlovo short. Stop VWAP ∓ 3 odchýlky, cieľ VWAP.
- **Stop a cieľ:** podľa predvolieb Pine (`slMode` MODEL, `tpMode` MID); trailing a break-even predvolene vypnuté.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
