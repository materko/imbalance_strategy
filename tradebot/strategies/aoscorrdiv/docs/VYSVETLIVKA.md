# AOS 041 Correlation Divergence Pro 1.0

> V jednej vete: keď sú trh a referencia korelované (nad 0,5), referencia sa otočí do rastu a trh za 30 sviečok ešte klesá, vstúpi sa long (dobehne ju) so stopom za sviečku; zrkadlovo short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Intermarket); referenčný trh číta feeder `aosdonchian/ref.py`, spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** korelácia zmien grafu a referencie za 30 sviečok (predošlý bar) > 0,5, ROC(30) grafu < 0 a ROC(30) referencie prekríži 0 nahor → long; zrkadlovo short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
