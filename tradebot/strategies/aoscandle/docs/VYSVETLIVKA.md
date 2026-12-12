# AOS 005 EMA / VWAP Candle Trailing Pro 1.0

> V jednej vete: keď sviečka zavrie cez EMA 50, vstúpi sa jej smerom so stopom za sviečkou a stop sa potom ťahá za každou sviečkou v smere obchodu.

Stratégia z katalógu AOS (11. 12. 2026).

## Ako obchoduje

- **Vstup:** sviečka zavrie nad EMA 50 (predošlá na nej alebo pod ňou) → long, zrkadlovo short. Voliteľne cez denný
  VWAP, cez jednu z čiar, alebo cez jednu a nad oboma.
- **Stop:** 1 tick pod low signálnej sviečky.
- **Výstup:** sviečkový trailing — po každej ďalšej rastovej sviečke (pri longu) sa stop posunie pod jej low.
  Cieľ predvolene nie je. Je to výnimka z predvolieb testov „bez trailingu“: trailing je podstata stratégie.
- Celý deň, filter hodín predvolene vypnutý.
