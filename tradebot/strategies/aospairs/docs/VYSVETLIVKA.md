# AOS 040 Pairs Spread Signal Pro 1.0

> V jednej vete: keď sa Z-score pomeru ceny k referenčnému trhu (30 sviečok) vráti nad −2, vstúpi sa long (graf zaostal) so stopom za sviečku; nad +2 zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Intermarket); referenčný trh číta feeder `aosdonchian/ref.py`, spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** z = Z-score log(close / referencia) za 30 sviečok; prekríži −2 nahor → long, +2 nadol → short. Obchoduje sa len graf, nie dvojnohý spread.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
