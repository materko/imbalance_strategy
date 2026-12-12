# AOS 011 ROC Momentum Pro 1.0

> V jednej vete: keď zmena ceny za 10 sviečok prekročí +0,2 % (−0,2 %), vstúpi sa v jej smere so stopom za sviečku a trailingom za každú ďalšiu sviečku.

Stratégia z katalógu AOS 007–011 (12. 12. 2026), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** ROC(`n` = 10) = zmena close v % proti close pred `n` sviečkami; prekríženie nad `threshold` = 0,2 % → long, pod −0,2 % → short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
