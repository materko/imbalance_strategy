# AOS 049 FVG Reversion Pro 1.0

> V jednej vete: keď cena zavrie späť nad hornou hranou poslednej medvedej medzery (FVG), vstúpi sa long so stopom za sviečku; nad býčou medzerou short.

Stratégia z katalógu AOS 022–056 (12. 12. 2026, druh Gap), spoločný rámec v `aosdonchian/frame.py`.

## Ako obchoduje

- **Vstup:** posledná medvedia FVG (high < low spred 2 sviečok): close ju prekríži nahor → long; býčia FVG prekrížená nadol → short.
- **Stop:** 1 tick za low (high) signálnej sviečky (`slMode` Sviečka), alebo 1,5 × ATR.
- **Výstup:** stop sa po každej uzavretej sviečke posunie za jej low / high (len uťahuje, aspoň tick od close).
  Cieľ ani break-even predvolene nie sú. Výnimka z predvolieb testov „bez trailingu“: trailing je predvolený v Pine.
- Obchodné hodiny 8:00–23:45 Bratislava (čas otvorenia sviečky).
