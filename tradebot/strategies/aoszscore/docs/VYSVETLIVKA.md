# AOS 021 ZScore Mean Reversion Pro 1.0

> V jednej vete: keď sa Z-score ceny (50 sviečok) vráti nad −2, vstúpi sa long so stopom 3,5 odchýlky pod priemerom a výstupom pri návrate k priemeru; zrkadlovo short.

Stratégia z katalógu AOS 017–021 (12. 12. 2026, druh Mean Reversion), spoločný rámec v `aosbbrev/range.py`.

## Ako obchoduje

- **Vstup:** Z = (close − SMA 50) / odchýlka prekríži −2 nahor → long, +2 nadol → short; stop SMA ∓ 3,5 odchýlky; výstup trhom pri Z ≥ 0 (≤ 0).
- **Stop a cieľ:** podľa predvolieb Pine (`slMode` MODEL, `tpMode` SIGNAL); trailing a break-even predvolene vypnuté.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
