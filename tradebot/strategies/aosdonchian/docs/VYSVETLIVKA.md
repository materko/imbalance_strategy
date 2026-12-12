# AOS 007 Donchian Momentum Pro 1.0

> V jednej vete: zavretie nad maximom (pod minimom) predošlých 20 sviečok s telom aspoň 60 % rozsahu otvorí obchod v smere prerazenia so stopom za sviečku a trailingom za každú ďalšiu sviečku.

Stratégia z katalógu AOS 007–011 (12. 12. 2026), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** zavretie nad najvyšším high (pod najnižším low) predošlých `n` = 20 sviečok; filter tela zapnutý (telo ≥ 60 % rozsahu).
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
