# AOS 006 Momentum Candle Trailing Pro 1.0

> V jednej vete: po silnej sviečke (veľké telo, rozsah nad 1,5 ATR, zavretie pri extréme) sa vstúpi jej smerom so stopom za ňou a stop sa ťahá za každou ďalšou sviečkou.

Stratégia z katalógu AOS (11. 12. 2026).

## Ako obchoduje

- **Vstup:** silná sviečka — telo aspoň 70 % rozsahu, rozsah aspoň 1,5 × ATR(14) predošlej sviečky a close v horných
  20 % rozsahu → long (zrkadlovo short).
- **Stop:** 1 tick pod low signálnej sviečky.
- **Výstup:** stop sa po každej uzavretej sviečke posunie pod jej low (len nahor). Cieľ predvolene nie je.
  Výnimka z predvolieb testov „bez trailingu“: trailing je podstata stratégie.
- Celý deň, filter hodín predvolene vypnutý.
