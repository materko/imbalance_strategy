# AOS 057 First Half Hour Momentum Research 1.0

> V jednej vete: znamienko výnosu od predošlého zavretia 16:00 do 10:00 New York určí smer obchodu v poslednej polhodine 15:30–16:00.

Výskumný prototyp z katalógu AOS 057–062 (12. 12. 2026, druh Momentum), spoločný rámec v `aosfirsthalf/research.py`.
Zdroj: Gao, Han, Li, Zhou (2018), Market intraday momentum, JFE 129, 394–414.

## Ako obchoduje

- **Vstup:** výnos close 16:00 (predošlý deň) → close 10:00 NY > 0 → long o 15:30, < 0 → short; výstup 16:00. Bez stopu (Pine).
- **Stop:** predvolene žiadny (Pine); port dá technický stop 50 R, veľkosť pri teste z R = 1,5 × ATR(14).
- **Výstup:** časom (pozri vstup); cieľ, BE a trailing predvolene vypnuté.
- Čas = čas zatvorenia sviečky v New Yorku.
