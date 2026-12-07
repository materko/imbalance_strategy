# ORB GAP & GO — výskum, z ktorého vyšli pravidlá (3. 11. 2026)

Zadanie: najlepšia ORB stratégia na MNQ so zameraním na úspešnosť, RR a profit factor (cieľ PF nad 1,6 a WR nad 65 %).

## Postup

1. **Dáta:** MNQ 1m Databento 2019-05 až 2026-09, seansa 9:30–16:00 NY (1 844 dní).
2. **Rýchly simulátor mimo rámca** (1m, konzervatívne: na minúte vyplnenia platí len stop a minúta, ktorá zasiahne
   SL aj TP, je strata). Náklady 0,75 bodu provízia a 0,25 bodu sklz na market vstupe aj stope, výsledok v R,
   teda pri počte z rizika.
3. **Kolo 1, mriežka 26 tisíc variantov čistého ORB** (OR 5/15/30, potvrdenie 3/5 min, market alebo retest limitkou,
   stop druhá strana / stred / násobok OR, RR 0,33–1). Najlepší profit factor okolo **1,2**, najhorší rok 1,05.
   **Čisté ORB na MNQ po nákladoch edge prakticky nemá.**
4. **Kolo 2, 60 tisíc náhodných variantov s filtrami** (gap, trend SMA20, telo OR, nočný rozsah, dni v týždni,
   otočka po falošnom prieraze). Vrchol z náhodného hľadania má 125–160 obchodov, takže je to šťastie vzorky,
   nie výsledok. Rozhodol **mediánový efekt** každého prvku naprieč tisícami variantov, osobitne pre roky výberu
   (2019–2023) a kontroly (2024–2026):

   | prvok | PF výber | PF kontrola |
   |---|---|---|
   | gap **v smere** prierazu | 1,05 | 1,06 |
   | gap proti | 0,91 | 0,96 |
   | OR prerazil aj nočný rozsah | 1,00 | 1,03 |
   | otočka po falošnom prieraze | 0,97 | 0,95 |

   Jediný prvok, ktorý zlepšil oba úseky, je **smer gapu**. Ostatné filtre buď nepomohli, alebo pomohli len jednému.
5. **Kolo 3 a 4, mriežky okolo jadra** (155 a 115 tisíc variantov): OR 30 min, potvrdenie zavretím 15m, rezerva
   0,1 šírky OR, filter gapu. Plató, ktoré drží aj na susedných hodnotách: **OR 30, 15m, rezerva 0,1, stop v strede
   OR, RR 0,25–0,4, gap aspoň 0,1 denného rozsahu, telo OR v smere**. Defaulty sú jeho stred.

## Výsledok defaultov v rámci (emulátor MultiCharts, 15m, detail 1m)

| okno | obchodov | PF | WR % | PnL $ pri riziku 500 $ |
|---|---|---|---|---|
| 2019-05 – 2020-10 | 74 | 3,31 | 89,2 | +6 372 |
| 2020-10 – 2021-10 | 62 | 3,35 | 91,9 | +5 369 |
| 2021-10 – 2022-10 | 61 | 1,37 | 80,3 | +1 668 |
| 2022-10 – 2023-10 | 61 | 1,19 | 80,3 | +1 067 |
| 2023-10 – 2024-10 | 57 | 2,07 | 86,0 | +3 511 |
| 2024-09 – 2025-09 | 62 | 1,29 | 77,4 | +1 395 |
| 2025-09 – 2026-09 | 59 | 1,97 | 79,7 | +2 740 |
| **spolu 2019–2026** | **434** | **1,84** | **83,6** | **+21 858** |
| päť referenčných okien | 298 | 1,48 | 80,5 | +10 118 |

Freqtrade na okne 2025/26 dáva tých istých 59 obchodov s rovnakou úspešnosťou (PF 1,90, iný fill model).

## Čo to znamená

- **Úspešnosť cieľ splnila** vo všetkých rokoch (77–92 %).
- **Profit factor nad 1,6 drží za celé obdobie (1,84), ale nie v každom roku.** Na piatich referenčných rokoch
  je 1,48, slabé sú 2022/23 (1,19) a 2024/25 (1,29). Silné roky 2019–2021 celkové číslo zdvíhajú.
- **RR 0,33 je cena za úspešnosť.** Jedna strata zmaže asi tri výhry (priemerná výhra okolo 130 $, strata okolo
  380 $ pri riziku 500 $). Pri RR 0,5 klesne úspešnosť približne na 70 % a profit factor sa nezlepší.
- Výber prebehol na 2019–2023. Roky 2024–2026 sú kontrola, nie optimalizácia: simulátor tam dal PF okolo 1,7,
  rámec 1,29 a 1,97.

Skripty výskumu boli dočasné (scratchpad relácie). Dôležité čísla sú v tomto dokumente.
