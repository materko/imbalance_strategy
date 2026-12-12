# AOS 009 Volatility Squeeze Pro 1.0

> V jednej vete: keď Bollingerove pásma vyjdú z Keltnerovho kanála (koniec squeeze) a do 5 sviečok cena zavrie mimo pásma, vstúpi sa v smere prerazenia so stopom za sviečku a trailingom za každú ďalšiu sviečku.

Stratégia z katalógu AOS 007–011 (12. 12. 2026), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** squeeze = BB(20, 2) vnútri KC(EMA 20 ± 1,5 × ATR 20); do `window` = 5 sviečok po jeho konci (nie počas neho) close prekríži horné (dolné) pásmo BB.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
