# AOS 018 RSI Mean Reversion Pro 1.0

> V jednej vete: keď RSI 14 vyjde nad 30 z prepredanosti, vstúpi sa long so stopom 1,5 ATR a výstupom pri RSI 50; z prekúpenosti zrkadlovo short.

Stratégia z katalógu AOS 017–021 (12. 12. 2026, druh Mean Reversion), spoločný rámec v `aosbbrev/range.py`.

## Ako obchoduje

- **Vstup:** RSI(14) prekríži 30 nahor → long, 70 nadol → short. Výstup trhom, keď RSI dosiahne 50 (alebo opačný extrém).
- **Stop a cieľ:** podľa predvolieb Pine (`slMode` ATR, `tpMode` SIGNAL); trailing a break-even predvolene vypnuté.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
