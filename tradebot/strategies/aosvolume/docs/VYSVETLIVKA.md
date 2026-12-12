# AOS 010 Volume Momentum Pro 1.0

> V jednej vete: sviečka s objemom aspoň 2× priemeru 20 predošlých sviečok s telom aspoň 60 % rozsahu otvorí obchod v jej smere so stopom za ňou a trailingom za každú ďalšiu sviečku.

Stratégia z katalógu AOS 007–011 (12. 12. 2026), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** objem ≥ `mult` = 2 × SMA objemu `n` = 20 predošlých sviečok, rastová sviečka → long, klesajúca → short; filter tela zapnutý (telo ≥ 60 % rozsahu).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
