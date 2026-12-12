# AOS 012 Supertrend Trend Pro 1.0

> V jednej vete: keď sa Supertrend (ATR 10, faktor 3) otočí nahor (nadol), vstúpi sa jeho smerom so stopom na čiare Supertrendu, stop ide za ňou a obchod sa zavrie pri obrate.

Stratégia z katalógu AOS 012–016 (12. 12. 2026), spoločný rámec v `aossupertrend/trend.py`.

## Ako obchoduje

- **Vstup:** obrat smeru Supertrendu (ATR `stLen` = 10, `stFactor` = 3) nahor → long, nadol → short.
- **Stop:** na čiare Supertrendu (`slMode` Indikátor); neplatná úroveň → 1 tick za sviečku.
- **Výstup:** stop sa po každej sviečke posunie na čiaru Supertrendu (len uťahuje). Pozícia sa zavrie aj pri strate trendu.
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
