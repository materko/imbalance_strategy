# AOS 058 Rest of Day Momentum Research 1.0

> V jednej vete: znamienko výnosu od predošlého zavretia 16:00 do 15:30 New York určí smer obchodu v poslednej polhodine.

Výskumný prototyp z katalógu AOS 057–062 (12. 12. 2026, druh Momentum), spoločný rámec v `aosfirsthalf/research.py`.
Zdroj: Baltussen, Da, Lammers, Martens (2021), Hedging demand and market intraday momentum, JFE 142, 377–403.

## Ako obchoduje

- **Vstup:** výnos close 16:00 (predošlý deň) → close 15:30 NY > 0 → long, < 0 → short; výstup 16:00. Bez stopu (Pine).
- **Stop:** predvolene žiadny (Pine); port dá technický stop 50 R, veľkosť pri teste z R = 1,5 × ATR(14).
- **Výstup:** časom (pozri vstup); cieľ, BE a trailing predvolene vypnuté.
- Čas = čas zatvorenia sviečky v New Yorku.
