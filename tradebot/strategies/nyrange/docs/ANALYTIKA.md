# Základná analytika — NY RANGE 1.0 (kanál) (`nyrange`)

Zmerané 2026-11-16 na `MNQ/USD` 1m, engine `multicharts`, poplatok 0.0018 % na stranu (zadané cez --fee), profil `tester/profiles/NYRANGE_RR2_WR.json`.

Dokument je **generovaný** — píše ho `cli checkup` celý znova, ručné úpravy sa stratia. Čo tu je a prečo práve to: [docs/ANALYTIKA.md](../../../../docs/ANALYTIKA.md).

```bash
python -m tester.webapp.cli checkup \
   --strategy nyrange \
   --profile tester/profiles/NYRANGE_RR2_WR.json \
   --pair MNQ/USD \
   --timeframe 1m \
   --fee 1.755e-05
```

## V čom je dobrá

- zisková v 5 z 5 referenčných okien
- 856 obchodov spolu — na štatistiku dosť
- break-even 0.0121 % je nad poplatkom 0.0018 % (rezerva +0.0103 bodu)
- edge nad poplatkom v 99 % bootstrapových vzoriek
- odlíšiteľná od náhody (+3.0 sigma proti náhodnému vstupu)
- edge drží aj v poslednom období (2025-06 - 2026-09 na 57. percentile toho, čo stratégia vyrobí sama od seba)
- žiadna vopred známa vlastnosť obchodov výsledok výrazne nekazí — niet čo filtrovať, ladiť sa dá len parametrami

## Kde má chyby

- 95. percentil max drawdownu 71.6 % (namerané 32.0 % medián) — na účet to treba mať
- pravdepodobnosť ruiny účtu 1.1 % pri riziku, s akým beh bežal
- charakter: prerazenie (breakout) (istota priemerná) — zaradenie je neisté, závery o tom, čo je pri nej normálne, treba brať opatrne
- 75.1 % obchodov končí na čase (session_end), nie na pláne — to je nastavenie okna seansy, nie vlastnosť vstupu

## Päť referenčných okien

Jeden rok o stratégii nepovie nič; rozhoduje **znamienko po rokoch**, nie súčet.

| okno | obchodov | PnL % | break-even % | max DD % | WR % | séria +/- | beh |
|---|---|---|---|---|---|---|---|
| 20211001-20221001 | 179 | +37.92 | 0.0146 | 18.3 | 52.0 | +6/-5 | `20261116-181105-1659b6` |
| 20221001-20231001 | 180 | +10.05 | 0.0039 | 59.6 | 44.4 | +6/-12 | `20261116-181108-86c64b` |
| 20231001-20241001 | 163 | +38.65 | 0.0088 | 23.2 | 50.9 | +5/-7 | `20261116-181114-80763c` |
| 20240904-20250904 | 165 | +69.63 | 0.0166 | 28.4 | 53.9 | +9/-7 | `20261116-181120-6cc363` |
| 20250904-20260904 | 181 | +51.32 | 0.0124 | 49.6 | 54.7 | +6/-5 | `20261116-181123-003405` |

Zisková v **5 z 5** okien, obchodov spolu 856, break-even celkom 0.0121 %. Okná sa prekrývajú, 12 obchodov započítaných dvakrát vypadlo.

## Charakter

**Prerazenie (breakout)** (istota priemerná)

- vstup po pohybe v smere obchodu (+1.71 ATR za 5 barov)
- medián držania 33 barov grafu
- winrate 51.4 %, payoff 1.15
- 0.48 obchodov za deň
- šikmosť výnosov +0.243

- **Čo je normálne:** Dlhé série strát sú normálne — platí sa nimi za tie prerazenia, ktoré vyjdú. Winrate pod 40 % je pri tomto type v poriadku.
- **Na čo pozor:** Falošné prerazenia v úzkom rozsahu. Filter na veľkosť pohybu a na to, či je trh vôbec v rozsahu, býva silnejšia páka než čokoľvek na výstupe.
- **Čo ladiť:** Prahy vstupu (aká veľká musí byť sviečka/pohyb) a RR. Nie winrate — ten sa dá zvýšiť len skrátením TP, a tým sa stratégia pokazí.

Výstupy: `session_end` 75.1 %, `stop_loss` 20 %, `take_profit` 4.9 %

Čo z čísel vyplýva pre tento typ: [docs/TYPY_STRATEGII.md](../../../../docs/TYPY_STRATEGII.md).

## Ktorá skupina obchodov kazí výsledok

Ziadna vopred zname vlastnost vysledok vyrazne nekazi (najviac +0.0054 % break-even). Filter ani model tu nema co najst - hladaj radsej v parametroch (hyperopt) alebo v inom podklade.


**Plánovaný RR**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| nad 2.01 R | 150 | 17.5 % | 42.7 | -0.0054 | 0.0175 | +0.0054 |
| 1.99 R – 2 R | 265 | 31.0 % | 52.8 | 0.0100 | 0.0132 | +0.0011 |
| do 1.99 R | 297 | 34.7 % | 51.2 | 0.0169 | 0.0097 | -0.0024 |
| 2 R – 2.01 R | 144 | 16.8 % | 58.3 | 0.0409 | 0.0085 | -0.0036 |

**Vzdialenosť stopu**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| do 0.2861 % | 215 | 25.1 % | 53.0 | 0.0081 | 0.0163 | +0.0042 |
| nad 0.6012 % | 213 | 24.9 % | 50.2 | 0.0113 | 0.0122 | +0.0001 |
| 0.4202 % – 0.6012 % | 214 | 25.0 % | 48.6 | 0.0130 | 0.0120 | -0.0001 |
| 0.2861 % – 0.4202 % | 214 | 25.0 % | 53.7 | 0.0205 | 0.0095 | -0.0026 |

**Volatilita voči normálu**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| nad 3.664 | 213 | 24.9 % | 44.1 | -0.0094 | 0.0162 | +0.0041 |
| do 2.453 | 216 | 25.2 % | 50.9 | 0.0092 | 0.0139 | +0.0018 |
| 2.453 – 3.047 | 213 | 24.9 % | 56.3 | 0.0186 | 0.0100 | -0.0021 |
| 3.047 – 3.664 | 214 | 25.0 % | 54.2 | 0.0258 | 0.0083 | -0.0038 |

## Je ten edge odlíšiteľný od náhody

Tá istá stratégia s náhodnými vstupmi — rovnako často, rovnakým smerom, s rovnakým SL/TP aj dĺžkou držania. Latka je edge **nad driftom trhu**, nie nad nulou.

| náhoda | break-even stratégie | break-even náhody | sigma | percentil |
|---|---|---|---|---|
| anytime (vstupy kedykoľvek v okne) | 0.0128 % | 0.0005 % ± 0.0041 | +3.02 | 100.0 |
| session (vstupy v tých istých hodinách, v akých obchoduje stratégia) | 0.0128 % | 0.0005 % ± 0.0059 | +2.07 | 98.2 |

Edge je odlisitelny od nahody (3.0 sigma, percentil 100.0).

## Slabne edge?

Posledné obdobie proti **vlastnej minulosti**: nie proti celkovému číslu (kratší úsek je prirodzene rozkolísanejší), ale proti rozdeleniu úsekov tej istej dĺžky, aké by tá istá stratégia vyrobila, keby sa edge nemenil.

| obdobie | obchodov | za mesiac | WR % | break-even % | percentil |
|---|---|---|---|---|---|
| 2021-10 - 2022-12 | 216 | 14.6 | 50.9 | 0.0132 | 56 |
| 2022-12 - 2024-03 | 213 | 14.4 | 47.9 | 0.0111 | 48 |
| 2024-03 - 2025-06 | 208 | 14.1 | 53.4 | 0.0110 | 44 |
| 2025-06 - 2026-09 | 219 | 14.8 | 53.4 | 0.0137 | 57 |

Hranice pre úsek veľkosti posledného obdobia: -0.0031 až +0.0275 % (medián 0.0119).

**DRZI** — posledné obdobie (2025-06 - 2026-09) je na 57. percentile, teda v medziach -0.0031 až +0.0275 %, ktoré tá istá stratégia vyrobí sama od seba. Úpadok v dátach vidieť nie je.

## Najdlhšie série

Koľko ziskov a koľko strát prišlo **za sebou** — to, čo priemerný winrate zamlčí a čo musí vydržať účet aj ten, kto stratégiu obchoduje. Obchody idú v poradí zatvorenia cez všetky okná; nulový obchod sériu preruší.

**Zisky za sebou: 9** — 2025-01-22T14:50 až 2025-02-06T16:00, spolu +1654.63, rovnako dlhých sérií 2.

| # | vstup | výstup | PnL | % | dôvod |
|---|---|---|---|---|---|
| 1 | 2025-01-22T14:50 | 2025-01-22T16:00 | +16.91 | +0.02 | `session_end` |
| 2 | 2025-01-23T15:24 | 2025-01-23T16:00 | +281.77 | +0.11 | `session_end` |
| 3 | 2025-01-24T15:03 | 2025-01-24T16:00 | +455.73 | +0.17 | `session_end` |
| 4 | 2025-01-27T16:00 | 2025-01-27T16:00 | +21.01 | +0.02 | `session_end` |
| 5 | 2025-01-28T15:23 | 2025-01-28T16:00 | +221.99 | +0.26 | `session_end` |
| 6 | 2025-01-31T15:03 | 2025-01-31T16:00 | +204.92 | +0.23 | `session_end` |
| 7 | 2025-02-04T15:01 | 2025-02-04T16:00 | +273.96 | +0.32 | `session_end` |
| 8 | 2025-02-05T15:30 | 2025-02-05T16:00 | +4.45 | +0.00 | `session_end` |
| 9 | 2025-02-06T15:25 | 2025-02-06T16:00 | +173.88 | +0.10 | `session_end` |

**Straty za sebou: 12** — 2022-12-30T15:48 až 2023-01-18T15:37, spolu -2406.70.

| # | vstup | výstup | PnL | % | dôvod |
|---|---|---|---|---|---|
| 1 | 2022-12-30T15:48 | 2022-12-30T16:00 | -263.84 | -0.24 | `session_end` |
| 2 | 2023-01-03T15:13 | 2023-01-03T16:00 | -86.31 | -0.13 | `session_end` |
| 3 | 2023-01-04T15:01 | 2023-01-04T16:00 | -3.54 | -0.01 | `session_end` |
| 4 | 2023-01-06T14:45 | 2023-01-06T15:36 | -317.76 | -1.47 | `stop_loss` |
| 5 | 2023-01-09T15:14 | 2023-01-09T15:33 | -443.06 | -0.28 | `stop_loss` |
| 6 | 2023-01-09T15:47 | 2023-01-09T16:00 | -129.89 | -0.19 | `session_end` |
| 7 | 2023-01-10T15:32 | 2023-01-10T16:00 | -177.57 | -0.40 | `session_end` |
| 8 | 2023-01-11T15:23 | 2023-01-11T15:53 | -491.48 | -0.43 | `stop_loss` |
| 9 | 2023-01-12T15:12 | 2023-01-12T16:00 | -84.80 | -0.37 | `session_end` |
| 10 | 2023-01-16T15:32 | 2023-01-16T16:00 | -19.53 | -0.00 | `session_end` |
| 11 | 2023-01-17T15:41 | 2023-01-17T16:00 | -5.44 | -0.01 | `session_end` |
| 12 | 2023-01-18T15:01 | 2023-01-18T15:37 | -383.46 | -0.54 | `stop_loss` |

## Interval okolo výsledku a čo to robí s účtom

Bootstrap po blokoch 10 obchodov, 10 000 opakovaní.

- break-even: namerané **0.0121 %**, medián 0.0121 %, 90 % interval 0.0046–0.0200 %
- P(edge > poplatok) = **98.6 %**
- max drawdown: medián 32.0 %, 95. percentil 71.6 %, najhorší 100.0 %
- najdlhšia séria strát: medián 9, 95. percentil 14 obchodov
- pravdepodobnosť ruiny účtu: 1.1 %
- aby 95 % ciest zostalo nad −20 %, riskuj najviac **152** na obchod pri účte 10 000

Bootstrap **nemeria pretrénovanie** — hovorí len o rozptyle vzorky. Proti pretrénovaniu chránia len okná, ktoré optimalizátor nevidel.

## Čo tu nie je

- **Iné trhy a timeframy.** Že myšlienka drží aj mimo trhu, na ktorom sa ladila, povie matica: `cli matrix --pairs all --timeframes 3m`.
- **Druhý engine.** Čísla sú z jedného enginu; signály sú v oboch rovnaké, fill model nie. Záver pre MultiCharts patrí emulátoru (`--engine multicharts`).
- **Hľadanie lepších parametrov.** Toto je fotka, nie ladenie — na to je `cli sweep` a `cli hyperopt`.

## Posudok (AI)

> **Posudok je starší než čísla** (písal sa k vzorke `ad4e51de`, tu je `7763e237`). Nech ho AI prepíše — čísla nižšie sa medzitým zmenili.

<!-- POSUDOK cisla=7763e237 -->

**Verdikt: smernicou neprešla — kandidát na forward test na papieri, nie na peniaze.** Profil `NYRANGE_RR2_WR`
(1m, okno 9:30–11:00, pivot 2, stop za 20 sviečkami, objem nad predošlou, len v smere sklonu, R:R 2) vznikol mriežkou
~900 kombinácií 16. 11. 2026; okno do 11:00 bolo vybrané na celej histórii, takže odložený rok nie je čistý.

1. **Na čo sa to hodí a na čo nie** — MNQ 1m v prvých 90 minútach New Yorku. Na NAS100 (Dukascopy CFD, 10/2021–9/2026,
   poplatok 2,5e-05) PF 0,98 pri 442 obchodoch — na CFD (FTMO) nepoužívať. Nominálne R:R 2 je zavádzajúce: 75 % obchodov
   končí o 11:00 na čase, cieľ zasiahne ~5 %; skutočná priemerná výhra 0,69 R, strata 0,61 R.
2. **Má to potenciál?** Slabý, ale nie nulový: 5 z 5 okien v pluse, +3,0 sigma proti náhodnému vstupu, 2× poplatok
   aj vstup o sviečku neskôr držia (PF 1,18, 5/5 okien). Proti: PF 1,04–1,40 po oknách (pod hranicou smernice 1,3),
   úzke plató (okno 10:30 / 11:30, pivot 3 a 2m graf sú výrazne horšie), DSR 0,17 pri 900 skúškach a NAS100 v strate.
   Plató drží len v dĺžke stopu (lookback 15–40 všetky roky v pluse).
3. **Čo treba dorobiť** — keďže zisk robí výstup na čase, nie cieľ: zvážiť výstup v čase ako vlastnú vlastnosť
   (napr. pevné držanie N minút) a cieľ v R nižšie; default sizing má byť 1 kontrakt ako v Pine.
4. **Čo otestovať ďalej** — forward test 4–8 týždňov na papieri (smernica krok 10); `cli run` na ES/MES s tým istým
   nastavením — ak aj ES pôjde do straty ako NAS100, je to vlastnosť MNQ dát z 2021–2026, nie trhu.
5. **Je to použiteľné, alebo je to o ničom?** Na live nie: PF 1,2 v backteste po zrážke 20–30 % naživo pravdepodobne
   nezarobí (smernica „Rátaj so zrážkou“) a na CFD neprešiel krok 8.
6. **Čo by som pridal** — filter na sklon kanála v ATR (len výrazne sklonené kanály v smere obchodu): režim „v smere
   sklonu“ je jediný, ktorý prežil mimo ladenia, a sila sklonu je prirodzené pokračovanie toho istého javu.

<!-- POSUDOK KONIEC -->
