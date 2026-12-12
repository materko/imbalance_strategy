# AOS 062 Time Series Momentum Research 1.0

> V jednej vete: na začiatku mesiaca sa drží long, keď trh za posledných 12 dokončených mesiacov zarobil, inak short; smer sa mení len pri zmene znamienka.

Výskumný prototyp z katalógu AOS 057–062 (12. 12. 2026, druh Trend Following), spoločný rámec v `aosfirsthalf/research.py`.
Zdroj: Moskowitz, Ooi, Pedersen (2012), Time series momentum, JFE 104, 228–250.

## Ako obchoduje

- **Vstup:** znamienko výnosu za 12 dokončených mesiacov (D1, mesačné prehodnotenie): > 0 → long, < 0 → short; pri zmene smeru výstup prvý denný close, vstup nasledujúci. Bez stopu (Pine).
- **Stop:** predvolene žiadny (Pine); port dá technický stop 50 R, veľkosť pri teste z R = 1,5 × ATR(14).
- **Výstup:** časom (pozri vstup); cieľ, BE a trailing predvolene vypnuté.
- Čas = čas zatvorenia sviečky v New Yorku.
