# AOS 016 Keltner Channel Trend Pro 1.0

> V jednej vete: keď cena zavrie nad horné (pod dolné) pásmo Keltnera (EMA 20 ± 2 ATR), vstúpi sa smerom prerazenia so stopom na strede kanála, stop ide za stredom a obchod sa zavrie pri návrate za stred.

Stratégia z katalógu AOS 012–016 (12. 12. 2026), spoločný rámec v `aossupertrend/trend.py`.

## Ako obchoduje

- **Vstup:** close prekríži horné pásmo Keltnera (EMA `kcLen` = 20 + `kcMult` = 2 × ATR 14) nahor → long, dolné nadol → short.
- **Stop:** na strede kanála (EMA 20, `slMode` Indikátor), alebo na opačnom pásme (`nativeMode`); neplatná úroveň → 1 tick za sviečku.
- **Výstup:** stop sa po každej sviečke posunie na stred kanála (len uťahuje). Pozícia sa zavrie aj pri strate trendu.
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
