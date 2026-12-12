# AOS 015 Parabolic SAR Trend Pro 1.0

> V jednej vete: keď cena zavrie nad Parabolic SAR (pod neho), vstúpi sa jej smerom so stopom na SAR, stop ide za SAR a obchod sa zavrie pri jeho prekrížení.

Stratégia z katalógu AOS 012–016 (12. 12. 2026), spoločný rámec v `aossupertrend/trend.py`.

## Ako obchoduje

- **Vstup:** close prekríži Parabolic SAR (0,02 / 0,02 / 0,2) nahor → long, nadol → short.
- **Stop:** na úrovni SAR (`slMode` Indikátor); neplatná úroveň → 1 tick za sviečku.
- **Výstup:** stop sa po každej sviečke posunie na SAR (len uťahuje). Pozícia sa zavrie aj pri strate trendu.
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
