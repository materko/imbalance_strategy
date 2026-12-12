# AOS 008 Opening Range Pro 1.0

> V jednej vete: prvé prerazenie rozsahu 9:30–9:45 New York zavretím otvorí obchod v smere prerazenia so stopom za sviečku a trailingom za každú ďalšiu sviečku.

Stratégia z katalógu AOS 007–011 (12. 12. 2026), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** rozsah = high / low sviečok otvorených 9:30–9:45 New York (`rngStartHHMM`–`rngEndHHMM`); po jeho skončení prvé zavretie nad high (pod low), keď predošlé zavretie bolo ešte vnútri. Len pre TF ≤ 15m.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
