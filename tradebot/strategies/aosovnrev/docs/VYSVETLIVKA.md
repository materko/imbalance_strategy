# AOS 060 Overnight Reversal Research 1.0

> V jednej vete: keď trh v noci (16:00 → 9:30 New York) klesol, o 9:30 sa kúpi a o 10:00 predá; po nočnom raste short.

Výskumný prototyp z katalógu AOS 057–062 (12. 12. 2026, druh Reversal), spoločný rámec v `aosfirsthalf/research.py`.
Zdroj: Iwanaga, Sakemoto (2026), Does overnight return predict the first half-hour return for U.S. market indices?.

## Ako obchoduje

- **Vstup:** nočný výnos close 16:00 → close 9:30 NY < 0 → long, > 0 → short o 9:30; výstup 10:00. Bez stopu (Pine).
- **Stop:** predvolene žiadny (Pine); port dá technický stop 50 R, veľkosť pri teste z R = 1,5 × ATR(14).
- **Výstup:** časom (pozri vstup); cieľ, BE a trailing predvolene vypnuté.
- Čas = čas zatvorenia sviečky v New Yorku.
