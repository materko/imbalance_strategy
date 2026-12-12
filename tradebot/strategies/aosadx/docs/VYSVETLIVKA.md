# AOS 014 ADX DMI Trend Pro 1.0

> V jednej vete: keď +DI prekríži −DI nahor (nadol) pri ADX aspoň 25, vstúpi sa v smere crossu so stopom 1,5 ATR, trailingom za sviečky a výstupom, keď sa DI otočia.

Stratégia z katalógu AOS 012–016 (12. 12. 2026), spoločný rámec v `aossupertrend/trend.py`.

## Ako obchoduje

- **Vstup:** +DI prekríži −DI nahor (nadol) a ADX(14) ≥ `threshold` = 25 (voliteľne rastúce ADX).
- **Stop:** 1,5 × ATR(14) od vstupu (`slMode` ATR).
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje). Pozícia sa zavrie aj pri strate trendu.
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
