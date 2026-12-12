# AOS 013 Triple EMA Trend Pro 1.0

> V jednej vete: keď sa EMA 20, 50 a 200 zoradia nad seba (pod seba), vstúpi sa v smere trendu so stopom za sviečku, trailingom za každú ďalšiu sviečku a výstupom, keď sa zoradenie rozpadne.

Stratégia z katalógu AOS 012–016 (12. 12. 2026), spoločný rámec v `aossupertrend/trend.py`.

## Ako obchoduje

- **Vstup:** model A: prvá sviečka, keď platí EMA 20 > EMA 50 > EMA 200 → long (zrkadlovo short); modely B a C (odraz od rýchlej / strednej EMA v zoradenom trende) sú voliteľné.
- **Stop:** 1 tick za low (high) signálnej sviečky.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje). Pozícia sa zavrie aj pri strate trendu.
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
