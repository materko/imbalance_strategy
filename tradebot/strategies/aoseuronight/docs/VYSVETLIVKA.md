# AOS 059 European Overnight Drift Research 1.0

> V jednej vete: každú noc sa o 2:00 New York (otvorenie Európy) kúpi a o 3:00 predá.

Výskumný prototyp z katalógu AOS 057–062 (12. 12. 2026, druh Session & Time), spoločný rámec v `aosfirsthalf/research.py`.
Zdroj: Boyarchenko, Larsen, Whelan (2021), The Overnight Drift in U.S. Equity Returns (NY Fed); aktualizácia 2026.

## Ako obchoduje

- **Vstup:** long na zavretí sviečky končiacej 2:00 NY, výstup 3:00. Len long, bez stopu (Pine).
- **Stop:** predvolene žiadny (Pine); port dá technický stop 50 R, veľkosť pri teste z R = 1,5 × ATR(14).
- **Výstup:** časom (pozri vstup); cieľ, BE a trailing predvolene vypnuté.
- Čas = čas zatvorenia sviečky v New Yorku.
