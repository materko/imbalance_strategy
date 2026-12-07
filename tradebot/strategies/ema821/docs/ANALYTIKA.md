# Základná analytika — EMA 8 / 21 CROSS 1.0 (`ema821`)

Zmerané 2026-11-25 na `MNQ/USD` 15m, engine `multicharts`, poplatok 0.0027 % na stranu (1.5 tick na stranu pri cene 13913.8 = 0.00270 %; odhad: polovica spreadu 0,5 ticku + provizia ~0,5 $ na stranu = 1 tick, spolu 1,5 ticku (0,375 bodu); spread z ohlcv dat nevidno), profil `mnq_databento_15m_ema200`.

Dokument je **generovaný** — píše ho `cli checkup` celý znova, ručné úpravy sa stratia. Čo tu je a prečo práve to: [docs/ANALYTIKA.md](../../../../docs/ANALYTIKA.md).

```bash
python -m tester.webapp.cli checkup \
   --strategy ema821 \
   --profile mnq_databento_15m_ema200 \
   --timeframe 15m
```

## V čom je dobrá

- 1303 obchodov spolu — na štatistiku dosť
- break-even 0.0070 % je nad poplatkom 0.0027 % (rezerva +0.0043 bodu)
- edge drží aj v poslednom období (2025-06 - 2026-09 na 40. percentile toho, čo stratégia vyrobí sama od seba)

## Kde má chyby

- zisková v 4 z 5 referenčných okien (20240904-20250904 v strate)
- edge nad poplatkom len v 74 % vzoriek — v zvyšku by burza zobrala viac, než stratégia zarobí
- 95. percentil max drawdownu 100.0 % (namerané 82.3 % medián) — na účet to treba mať
- pravdepodobnosť ruiny účtu 36.9 % pri riziku, s akým beh bežal
- proti náhode len +0.7 sigma: náznak, nie dôkaz
- charakter: prerazenie (breakout) (istota priemerná) — zaradenie je neisté, závery o tom, čo je pri nej normálne, treba brať opatrne
- najhoršia skupina '7 h – 13 h' vlastnosti 'Hodina vstupu (UTC)': 305 obchodov (23.4 %), bez nej by break-even bol o +0.0131 lepší

## Päť referenčných okien

Jeden rok o stratégii nepovie nič; rozhoduje **znamienko po rokoch**, nie súčet.

| okno | obchodov | PnL % | break-even % | max DD % | WR % | séria +/- | beh |
|---|---|---|---|---|---|---|---|
| 20211001-20221001 | 283 | +23.86 | 0.0094 | 65.3 | 41.0 | +7/-12 | `20261125-152510-81eae5` |
| 20221001-20231001 | 206 | +100.84 | 0.0306 | 28.5 | 45.1 | +6/-7 | `20261125-152513-e65ab7` |
| 20231001-20241001 | 214 | +28.46 | 0.0081 | 65.4 | 41.6 | +6/-11 | `20261125-152516-e225f3` |
| 20240904-20250904 | 297 | -66.61 | -0.0062 | 94.0 | 38.0 | +5/-8 | `20261125-152519-5290a7` |
| 20250904-20260904 | 329 | +60.75 | 0.0112 | 35.7 | 42.0 | +5/-10 | `20261125-152522-91b850` |

Zisková v **4 z 5** okien, obchodov spolu 1303, break-even celkom 0.0070 %. Okná sa prekrývajú, 26 obchodov započítaných dvakrát vypadlo.

## Charakter

**Prerazenie (breakout)** (istota priemerná)

- vstup po pohybe v smere obchodu (+0.29 ATR za 5 barov)
- medián držania 25.7 barov grafu
- winrate 41.14 %, payoff 1.481
- 0.72 obchodov za deň
- šikmosť výnosov +0.566

- **Čo je normálne:** Dlhé série strát sú normálne — platí sa nimi za tie prerazenia, ktoré vyjdú. Winrate pod 40 % je pri tomto type v poriadku.
- **Na čo pozor:** Falošné prerazenia v úzkom rozsahu. Filter na veľkosť pohybu a na to, či je trh vôbec v rozsahu, býva silnejšia páka než čokoľvek na výstupe.
- **Čo ladiť:** Prahy vstupu (aká veľká musí byť sviečka/pohyb) a RR. Nie winrate — ten sa dá zvýšiť len skrátením TP, a tým sa stratégia pokazí.

Výstupy: `stop_loss` 58.7 %, `take_profit` 41.1 %, `force_exit` 0.2 %

Čo z čísel vyplýva pre tento typ: [docs/TYPY_STRATEGII.md](../../../../docs/TYPY_STRATEGII.md).

## Ktorá skupina obchodov kazí výsledok

Najhorsia skupina je '7 h – 13 h' vlastnosti 'Hodina vstupu (UTC)': 305 obchodov (23.4 %), break-even -0.0223 % oproti 0.007 % celku. Bez nej by break-even bol 0.0201 % (+0.0131). Ziadny parameter tuto vlastnost priamo neriadi, takze ak sa to potvrdi aj na inych oknach, je to kandidat na filter.


**Hodina vstupu (UTC)**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| 7 h – 13 h | 305 | 23.4 % | 34.1 | -0.0223 | 0.0201 | +0.0131 |
| 13 h – 17 h | 317 | 24.3 % | 42.6 | 0.0171 | 0.0043 | -0.0027 |
| nad 17 h | 313 | 24.0 % | 42.8 | 0.0184 | 0.0044 | -0.0026 |
| do 7 h | 368 | 28.2 % | 44.3 | 0.0233 | 0.0000 | -0.0070 |

**Volatilita voči normálu**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| do 0.9 | 326 | 25.0 % | 37.4 | -0.0091 | 0.0147 | +0.0077 |
| 1.163 – 1.585 | 326 | 25.0 % | 41.7 | 0.0109 | 0.0059 | -0.0011 |
| nad 1.585 | 325 | 24.9 % | 41.5 | 0.0113 | 0.0059 | -0.0011 |
| 0.9 – 1.163 | 326 | 25.0 % | 43.9 | 0.0199 | 0.0021 | -0.0049 |

**Kde v rozsahu, v smere obchodu**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| 0.6078 – 0.7632 | 326 | 25.0 % | 36.8 | -0.0119 | 0.0142 | +0.0072 |
| nad 0.8755 | 325 | 24.9 % | 41.5 | 0.0061 | 0.0072 | +0.0002 |
| 0.7632 – 0.8755 | 326 | 25.0 % | 41.4 | 0.0089 | 0.0064 | -0.0006 |
| do 0.6078 | 326 | 25.0 % | 44.8 | 0.0238 | -0.0001 | -0.0071 |

## Je ten edge odlíšiteľný od náhody

Tá istá stratégia s náhodnými vstupmi — rovnako často, rovnakým smerom, s rovnakým SL/TP aj dĺžkou držania. Latka je edge **nad driftom trhu**, nie nad nulou.

| náhoda | break-even stratégie | break-even náhody | sigma | percentil |
|---|---|---|---|---|
| anytime (vstupy kedykoľvek v okne) | 0.0111 % | 0.0015 % ± 0.0131 | +0.73 | 77.0 |
| session (vstupy v tých istých hodinách, v akých obchoduje stratégia) | 0.0111 % | 0.0015 % ± 0.0131 | +0.73 | 77.0 |

Neodlisitelne od nahody (+0.7 sigma, percentil 77.0). Vyber vstupu k vysledku nepridava nic, co by sa nedalo dostat aj hodom mincou.

## Slabne edge?

Posledné obdobie proti **vlastnej minulosti**: nie proti celkovému číslu (kratší úsek je prirodzene rozkolísanejší), ale proti rozdeleniu úsekov tej istej dĺžky, aké by tá istá stratégia vyrobila, keby sa edge nemenil.

| obdobie | obchodov | za mesiac | WR % | break-even % | percentil |
|---|---|---|---|---|---|
| 2021-10 - 2022-12 | 349 | 23.7 | 42.1 | 0.0160 | 75 |
| 2022-12 - 2024-03 | 204 | 13.8 | 44.1 | 0.0250 | 85 |
| 2024-03 - 2025-06 | 353 | 23.9 | 39.1 | -0.0020 | 25 |
| 2025-06 - 2026-09 | 397 | 26.9 | 40.5 | 0.0037 | 40 |

Hranice pre úsek veľkosti posledného obdobia: -0.0131 až +0.0283 % (medián 0.0068).

**DRZI** — posledné obdobie (2025-06 - 2026-09) je na 40. percentile, teda v medziach -0.0131 až +0.0283 %, ktoré tá istá stratégia vyrobí sama od seba. Úpadok v dátach vidieť nie je.

## Najdlhšie série

Koľko ziskov a koľko strát prišlo **za sebou** — to, čo priemerný winrate zamlčí a čo musí vydržať účet aj ten, kto stratégiu obchoduje. Obchody idú v poradí zatvorenia cez všetky okná; nulový obchod sériu preruší.

**Zisky za sebou: 7** — 2021-10-13T19:00 až 2021-11-03T19:42, spolu +3781.66.

| # | vstup | výstup | PnL | % | dôvod |
|---|---|---|---|---|---|
| 1 | 2021-10-13T19:00 | 2021-10-14T00:10 | +667.03 | +0.45 | `take_profit` |
| 2 | 2021-10-14T02:15 | 2021-10-14T14:01 | +578.79 | +0.98 | `take_profit` |
| 3 | 2021-10-14T20:00 | 2021-10-19T10:54 | +620.36 | +2.06 | `take_profit` |
| 4 | 2021-10-19T14:15 | 2021-10-26T06:46 | +471.33 | +1.54 | `take_profit` |
| 5 | 2021-10-26T07:45 | 2021-10-29T16:24 | +404.81 | +1.30 | `take_profit` |
| 6 | 2021-10-29T18:45 | 2021-11-02T15:44 | +375.79 | +1.19 | `take_profit` |
| 7 | 2021-11-02T17:00 | 2021-11-03T19:42 | +663.54 | +1.04 | `take_profit` |

**Straty za sebou: 12** — 2022-04-27T10:30 až 2022-05-05T13:44, spolu -4684.11.

| # | vstup | výstup | PnL | % | dôvod |
|---|---|---|---|---|---|
| 1 | 2022-04-27T10:30 | 2022-04-28T07:12 | -276.92 | -1.05 | `stop_loss` |
| 2 | 2022-04-28T11:15 | 2022-04-28T12:30 | -340.86 | -0.64 | `stop_loss` |
| 3 | 2022-04-28T15:45 | 2022-04-28T16:18 | -479.76 | -0.61 | `stop_loss` |
| 4 | 2022-04-29T03:30 | 2022-04-29T11:52 | -415.30 | -0.52 | `stop_loss` |
| 5 | 2022-04-29T12:30 | 2022-04-29T12:33 | -423.74 | -0.40 | `stop_loss` |
| 6 | 2022-04-29T14:00 | 2022-04-29T14:17 | -290.44 | -1.08 | `stop_loss` |
| 7 | 2022-05-02T05:45 | 2022-05-03T02:02 | -412.91 | -1.60 | `stop_loss` |
| 8 | 2022-05-03T04:15 | 2022-05-03T10:26 | -368.82 | -0.70 | `stop_loss` |
| 9 | 2022-05-03T14:00 | 2022-05-03T14:09 | -461.64 | -0.44 | `stop_loss` |
| 10 | 2022-05-03T15:15 | 2022-05-03T16:07 | -392.73 | -0.50 | `stop_loss` |
| 11 | 2022-05-03T23:45 | 2022-05-04T13:33 | -457.06 | -0.35 | `stop_loss` |
| 12 | 2022-05-05T09:15 | 2022-05-05T13:44 | -363.94 | -1.35 | `stop_loss` |

## Interval okolo výsledku a čo to robí s účtom

Bootstrap po blokoch 10 obchodov, 10 000 opakovaní.

- break-even: namerané **0.0070 %**, medián 0.0070 %, 90 % interval -0.0043–0.0185 %
- P(edge > poplatok) = **73.9 %**
- max drawdown: medián 82.3 %, 95. percentil 100.0 %, najhorší 100.0 %
- najdlhšia séria strát: medián 12, 95. percentil 17 obchodov
- pravdepodobnosť ruiny účtu: 36.9 %
- aby 95 % ciest zostalo nad −20 %, riskuj najviac **38** na obchod pri účte 10 000

Bootstrap **nemeria pretrénovanie** — hovorí len o rozptyle vzorky. Proti pretrénovaniu chránia len okná, ktoré optimalizátor nevidel.

## Čo tu nie je

- **Iné trhy a timeframy.** Že myšlienka drží aj mimo trhu, na ktorom sa ladila, povie matica: `cli matrix --pairs all --timeframes 3m`.
- **Druhý engine.** Čísla sú z jedného enginu; signály sú v oboch rovnaké, fill model nie. Záver pre MultiCharts patrí emulátoru (`--engine multicharts`).
- **Hľadanie lepších parametrov.** Toto je fotka, nie ladenie — na to je `cli sweep` a `cli hyperopt`.

## Posudok (AI)

Chýba. Napíše ho AI: prečíta čísla vyššie a odpovie na týchto šesť otázok. Text patrí **medzi značky** nižšie, aby ho ďalší `cli checkup` preniesol ďalej.

1. **Na čo sa to hodí a na čo nie** — trh, timeframe, režim, veľkosť účtu; kde by to isté číslo znamenalo niečo iné.
2. **Má to potenciál?** Čo z čísel hovorí, že za tým je skutočný jav, a čo hovorí, že je to vlastnosť vzorky.
3. **Čo treba dorobiť** v samotnej stratégii — filtre, výstupy, sizing, sviatky a seansy, chýbajúce parametre.
4. **Čo otestovať ďalej** — konkrétne príkazy (`cli sweep`, `cli matrix`, `cli hyperopt`, druhý engine) a čo by ich výsledok rozhodol.
5. **Je to použiteľné, alebo je to o ničom?** Odpoveď má byť jednoznačná; „ešte uvidíme" je odpoveď len vtedy, keď je za ňou konkrétny test.
6. **Čo by som pridal** — nápad, ktorý v stratégii nie je a z týchto čísel dáva zmysel.
<!-- POSUDOK cisla=ad6c555b -->

**1. Na čo sa to hodí a na čo nie.** MNQ / NQ 15m, celý deň, profil `mnq_databento_15m_ema200` (stop EMA 200, RR 1,5, min. stop 1 ATR). Pri riziku 500 $ na účte 10 k$ je drawdown 65–94 % a ruina 37 % — na prop účet ani malý účet sa nehodí; ak vôbec, tak s rizikom 0,5–1 % účtu. Zadanie (stop EMA 21 bez limitu stopu) sa nehodí nikam: hrubý výsledok ~0 R a stopy 2–5 bodov urobia z poplatkov hlavnú položku.

**2. Má to potenciál?** Slabý. Proti náhode len +0,7 sigma (percentil 77) — výber vstupu nepridáva nič, čo by nedal hod mincou. Rezerva nad poplatkom je malá (break-even 0,0070 % vs. poplatok 0,0027 %, edge nad poplatkom len v 74 % vzoriek). Najdôležitejšie: **mimo vzorky mriežky** (2019/20 a 2020/21) EMA 200 / RR 1,5 prehrala oba roky (PF 0,96 a 0,93); 4 z 5 ziskových okien 2021–2026 sú teda z veľkej časti výber zo 56 kombinácií. Pôvodné meranie odrazov od EMA 8 (+3 p. b. nad kontrolou, každý rok) je reálny jav, ale na 1 ATR a vstupe na zavretí je príliš malý, aby prežil poplatky a sklz.

**3. Čo treba dorobiť.** Bez limitu stopu (`minSlAtr`) je stratégia rozbitá — default by mal byť aspoň 1 ATR. Najhoršia skupina sú vstupy 7–13 h UTC (európska seansa a otvorenie NY, 23 % obchodov, bez nich break-even +0,013): okno po hodinách treba overiť, nie len 9:30–16:00. Chýba výstup v čase / pred koncom seansy a filter smeru vyššieho TF.

**4. Čo otestovať ďalej.** `cli sweep --param minSlAtr=0.5,1,1.5,2 --param slowLen=21,55,200` na všetkých siedmich ročných oknách 2019–2026 (nie len piatich) — ak žiadna kombinácia nie je v zisku aspoň 6 zo 7 rokov, stratégiu zahodiť. Druhý engine (Freqtrade, `--wallet 5000000`) už dal podobné čísla (PF 1,10 vs. 1,07 emulátor). `cli nulltest` na víťazovi mriežky.

**5. Je to použiteľné, alebo je to o ničom?** V tejto podobe **o ničom** — nenasadzovať. Na mimo-vzorkových rokoch prehráva, proti náhode sa neodlišuje a riziko ruiny je vysoké. Dôvod pokračovať je len jeden: test v bode 4; ak neprejde, uzavrieť.

**6. Čo by som pridal.** Vstup **limitkou na EMA 8** (odraz, ktorý meranie ukázalo) namiesto marketu na zavretí za ňou — vstup na zavretí platí za sklz práve tú časť pohybu, v ktorej je edge. Plus filter trendu (cena nad/pod EMA 200 na 1h) a vstupy len v NY seanse bez prvých 30 minút.

<!-- POSUDOK KONIEC -->
