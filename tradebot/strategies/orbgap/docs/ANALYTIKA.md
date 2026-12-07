# Základná analytika — ORB GAP & GO 1.0 (`orbgap`)

Zmerané 2026-11-03 na `MNQ/USD` 15m, engine `multicharts`, poplatok 0.0027 % na stranu (1.5 tick na stranu pri cene 13913.8 = 0.00270 %; odhad: polovica spreadu 0,5 ticku + provizia ~0,5 $ na stranu = 1 tick, spolu 1,5 ticku (0,375 bodu); spread z ohlcv dat nevidno), profil `mnq_databento_15m`.

Dokument je **generovaný** — píše ho `cli checkup` celý znova, ručné úpravy sa stratia. Čo tu je a prečo práve to: [docs/ANALYTIKA.md](../../../../docs/ANALYTIKA.md).

```bash
python -m tester.webapp.cli checkup \
   --strategy orbgap \
   --profile mnq_databento_15m \
   --pair MNQ/USD \
   --timeframe 15m
```

## V čom je dobrá

- zisková v 5 z 5 referenčných okien
- 298 obchodov spolu — na štatistiku dosť
- break-even 0.0200 % je nad poplatkom 0.0027 % (rezerva +0.0173 bodu)
- edge nad poplatkom v 100 % bootstrapových vzoriek
- drawdown drží: 95. percentil 20.0 %
- odlíšiteľná od náhody (+3.7 sigma proti náhodnému vstupu)
- edge drží aj v poslednom období (2025-06 - 2026-09 na 59. percentile toho, čo stratégia vyrobí sama od seba)

## Kde má chyby

- charakter: prerazenie (breakout) (istota priemerná) — zaradenie je neisté, závery o tom, čo je pri nej normálne, treba brať opatrne
- najhoršia skupina 'žiadna' vlastnosti 'Makro udalosť v ten deň': 259 obchodov (86.9 %), bez nej by break-even bol o +0.0200 lepší

## Päť referenčných okien

Jeden rok o stratégii nepovie nič; rozhoduje **znamienko po rokoch**, nie súčet.

| okno | obchodov | PnL % | break-even % | max DD % | WR % | séria +/- | beh |
|---|---|---|---|---|---|---|---|
| 20211001-20221001 | 61 | +16.68 | 0.0222 | 9.0 | 80.3 | +8/-1 | `20261103-172825-fda783` |
| 20221001-20231001 | 61 | +10.67 | 0.0115 | 12.2 | 80.3 | +16/-2 | `20261103-172828-445d04` |
| 20231001-20241001 | 57 | +35.11 | 0.0287 | 6.4 | 86.0 | +11/-1 | `20261103-172831-6c9a9c` |
| 20240904-20250904 | 62 | +13.95 | 0.0132 | 9.5 | 77.4 | +11/-2 | `20261103-172834-35ae94` |
| 20250904-20260904 | 59 | +27.41 | 0.0276 | 6.7 | 79.7 | +19/-2 | `20261103-172837-ffe6c2` |

Zisková v **5 z 5** okien, obchodov spolu 298, break-even celkom 0.0200 %. Okná sa prekrývajú, 2 obchodov započítaných dvakrát vypadlo.

## Charakter

**Prerazenie (breakout)** (istota priemerná)

- vstup po pohybe v smere obchodu (+1.77 ATR za 5 barov)
- medián držania 1.4 barov grafu
- winrate 80.54 %, payoff 0.358
- 0.17 obchodov za deň
- šikmosť výnosov -2.063

- **Čo je normálne:** Dlhé série strát sú normálne — platí sa nimi za tie prerazenia, ktoré vyjdú. Winrate pod 40 % je pri tomto type v poriadku.
- **Na čo pozor:** Falošné prerazenia v úzkom rozsahu. Filter na veľkosť pohybu a na to, či je trh vôbec v rozsahu, býva silnejšia páka než čokoľvek na výstupe.
- **Čo ladiť:** Prahy vstupu (aká veľká musí byť sviečka/pohyb) a RR. Nie winrate — ten sa dá zvýšiť len skrátením TP, a tým sa stratégia pokazí.

Výstupy: `take_profit` 79.5 %, `stop_loss` 15.8 %, `session_end` 4.7 %

Čo z čísel vyplýva pre tento typ: [docs/TYPY_STRATEGII.md](../../../../docs/TYPY_STRATEGII.md).

## Ktorá skupina obchodov kazí výsledok

Najhorsia skupina je 'žiadna' vlastnosti 'Makro udalosť v ten deň': 259 obchodov (86.9 %), break-even 0.0175 % oproti 0.02 % celku. Bez nej by break-even bol 0.04 % (+0.0200). Je to ale VACSINA obchodov, takze to nie je filter, ale nastavenie: hladaj parameter, ktory tuto vlastnost riadi.


**Makro udalosť v ten deň**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| žiadna | 259 | 86.9 % | 79.5 | 0.0175 | 0.0400 | +0.0200 |
| FOMC | 11 | 3.7 % | 81.8 | 0.0223 | 0.0200 | +0.0000 |
| CPI | 13 | 4.4 % | 84.6 | 0.0320 | 0.0195 | -0.0005 |
| NFP | 14 | 4.7 % | 92.9 | 0.0656 | 0.0185 | -0.0015 |

**Pred vyhlásením, alebo po ňom**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| bez udalosti | 259 | 86.9 % | 79.5 | 0.0175 | 0.0400 | +0.0200 |
| pred vyhlásením | 12 | 4.0 % | 83.3 | 0.0269 | 0.0198 | -0.0002 |
| po vyhlásení | 27 | 9.1 % | 88.9 | 0.0468 | 0.0179 | -0.0021 |

**Vzdialenosť stopu**

| skupina | obchodov | podiel | WR % | break-even % | bez nej | zmena |
|---|---|---|---|---|---|---|
| do 0.3662 % | 75 | 25.2 % | 80.0 | 0.0093 | 0.0289 | +0.0089 |
| 0.5034 % – 0.6679 % | 74 | 24.8 % | 78.4 | 0.0182 | 0.0204 | +0.0004 |
| 0.3662 % – 0.5034 % | 75 | 25.2 % | 81.3 | 0.0294 | 0.0168 | -0.0032 |
| nad 0.6679 % | 74 | 24.8 % | 82.4 | 0.0448 | 0.0169 | -0.0031 |

## Je ten edge odlíšiteľný od náhody

Tá istá stratégia s náhodnými vstupmi — rovnako často, rovnakým smerom, s rovnakým SL/TP aj dĺžkou držania. Latka je edge **nad driftom trhu**, nie nad nulou.

| náhoda | break-even stratégie | break-even náhody | sigma | percentil |
|---|---|---|---|---|
| anytime (vstupy kedykoľvek v okne) | 0.0249 % | 0.0001 % ± 0.0067 | +3.72 | 100.0 |
| session (vstupy v tých istých hodinách, v akých obchoduje stratégia) | 0.0249 % | 0.0000 % ± 0.0082 | +3.03 | 99.9 |

Edge je odlisitelny od nahody (3.7 sigma, percentil 100.0).

## Slabne edge?

Posledné obdobie proti **vlastnej minulosti**: nie proti celkovému číslu (kratší úsek je prirodzene rozkolísanejší), ale proti rozdeleniu úsekov tej istej dĺžky, aké by tá istá stratégia vyrobila, keby sa edge nemenil.

| obdobie | obchodov | za mesiac | WR % | break-even % | percentil |
|---|---|---|---|---|---|
| 2021-10 - 2022-12 | 72 | 4.9 | 79.2 | 0.0170 | 39 |
| 2022-12 - 2024-03 | 82 | 5.6 | 82.9 | 0.0190 | 47 |
| 2024-03 - 2025-06 | 70 | 4.8 | 82.9 | 0.0212 | 56 |
| 2025-06 - 2026-09 | 74 | 5.0 | 77.0 | 0.0222 | 59 |

Hranice pre úsek veľkosti posledného obdobia: +0.0039 až +0.0374 % (medián 0.0200).

**DRZI** — posledné obdobie (2025-06 - 2026-09) je na 59. percentile, teda v medziach +0.0039 až +0.0374 %, ktoré tá istá stratégia vyrobí sama od seba. Úpadok v dátach vidieť nie je.

## Najdlhšie série

Koľko ziskov a koľko strát prišlo **za sebou** — to, čo priemerný winrate zamlčí a čo musí vydržať účet aj ten, kto stratégiu obchoduje. Obchody idú v poradí zatvorenia cez všetky okná; nulový obchod sériu preruší.

**Zisky za sebou: 19** — 2026-03-20T14:15 až 2026-07-07T14:25, spolu +2280.39.

| # | vstup | výstup | PnL | % | dôvod |
|---|---|---|---|---|---|
| 1 | 2026-03-20T14:15 | 2026-03-20T17:32 | +81.89 | +0.17 | `take_profit` |
| 2 | 2026-03-23T14:30 | 2026-03-23T15:02 | +145.68 | +0.15 | `take_profit` |
| 3 | 2026-03-27T17:30 | 2026-03-27T19:04 | +120.48 | +0.26 | `take_profit` |
| 4 | 2026-04-01T15:00 | 2026-04-01T15:55 | +89.88 | +0.19 | `take_profit` |
| 5 | 2026-04-07T14:15 | 2026-04-07T15:02 | +112.41 | +0.23 | `take_profit` |
| 6 | 2026-04-14T14:15 | 2026-04-14T14:28 | +120.66 | +0.08 | `take_profit` |
| 7 | 2026-04-17T14:15 | 2026-04-17T14:33 | +106.23 | +0.10 | `take_profit` |
| 8 | 2026-04-21T14:15 | 2026-04-21T14:17 | +132.31 | +0.08 | `take_profit` |
| 9 | 2026-04-29T14:30 | 2026-04-29T14:35 | +112.12 | +0.10 | `take_profit` |
| 10 | 2026-05-05T15:15 | 2026-05-05T17:51 | +113.93 | +0.10 | `take_profit` |
| 11 | 2026-05-06T15:00 | 2026-05-06T15:19 | +147.84 | +0.13 | `take_profit` |
| 12 | 2026-05-07T14:15 | 2026-05-07T14:21 | +152.67 | +0.09 | `take_profit` |
| 13 | 2026-05-08T14:45 | 2026-05-08T15:06 | +96.36 | +0.17 | `take_profit` |
| 14 | 2026-05-12T14:30 | 2026-05-12T14:31 | +150.73 | +0.13 | `take_profit` |
| 15 | 2026-05-20T14:45 | 2026-05-20T14:55 | +145.69 | +0.12 | `take_profit` |
| 16 | 2026-06-05T15:15 | 2026-06-05T15:38 | +134.30 | +0.23 | `take_profit` |
| 17 | 2026-06-15T15:30 | 2026-06-15T16:01 | +92.67 | +0.15 | `take_profit` |
| 18 | 2026-06-16T14:30 | 2026-06-16T14:31 | +89.19 | +0.15 | `take_profit` |
| 19 | 2026-07-07T14:15 | 2026-07-07T14:25 | +135.34 | +0.23 | `take_profit` |

**Straty za sebou: 2** — 2023-01-11T15:30 až 2023-01-17T15:42, spolu -942.66, rovnako dlhých sérií 6.

| # | vstup | výstup | PnL | % | dôvod |
|---|---|---|---|---|---|
| 1 | 2023-01-11T15:30 | 2023-01-11T15:53 | -476.90 | -0.52 | `stop_loss` |
| 2 | 2023-01-17T15:15 | 2023-01-17T15:42 | -465.76 | -0.67 | `stop_loss` |

## Interval okolo výsledku a čo to robí s účtom

Bootstrap po blokoch 10 obchodov, 10 000 opakovaní.

- break-even: namerané **0.0200 %**, medián 0.0201 %, 90 % interval 0.0117–0.0285 %
- P(edge > poplatok) = **100.0 %**
- max drawdown: medián 11.2 %, 95. percentil 20.0 %, najhorší 43.0 %
- najdlhšia séria strát: medián 2, 95. percentil 3 obchodov
- pravdepodobnosť ruiny účtu: 0.0 %
- aby 95 % ciest zostalo nad −20 %, riskuj najviac **741** na obchod pri účte 10 000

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
<!-- POSUDOK cisla=bd6ea917 -->

**1. Na čo sa to hodí a na čo nie.** Na MNQ / NQ v seanse New York, 15m graf, malé a prop účty s denným limitom:
najhorší deň je jedna strata (jeden obchod za deň) a pozícia nikdy nejde cez noc (o 15:45 NY je všetko von). Nehodí
sa tam, kde by vadil malý zisk na obchod alebo vyššie náklady: break-even 0,020 % je síce sedemkrát nad poplatkom,
ale s cieľom 0,33 R zje každý tick sklzu navyše citeľný kus výhry. Iné trhy (ES, MGC) a iné TF neboli testované;
pravidlá sa ladili na MNQ.

**2. Má to potenciál?** Áno, s výhradou veľkosti. Za jav hovorí: zisková v 5 z 5 okien aj v dvoch starších rokoch
mimo nich (2019–2021, PF 3,3), +3,7 sigma proti náhodnému vstupu, posledné obdobie na 59. percentile vlastného
rozdelenia (edge neslabne) a filter gapu, ktorý zlepšil ORB na rokoch výberu aj kontroly v tisícoch variantov, nie
v jednom (`VYSKUM.md`). Za vlastnosť vzorky hovorí, že profit factor kolíše 1,19 až 3,35 a silné roky 2019–2021 nesú
celkové číslo: na piatich referenčných oknách je PF 1,48, nie 1,84.

**3. Čo treba dorobiť.** (a) **Strop počtu kontraktov a `skipOverRisk`** pre prop účty — pri tesnom strede OR
počet z rizika rastie a sklz na stope sa násobí. (b) **Sviatky a skrátené seansy**: deň po sviatku berie „predošlé
zavretie“ z poslednej plnej seansy, čo je správne, ale skrátená seansa (napr. deň po Thanksgiving) dá malý rozsah do
priemeru. (c) **C# prepis** (`orbgapnet`), ak má ísť na NinjaTrader / MT5 — logika je krátka a bez informatívneho TF.

**4. Čo otestovať ďalej.** `cli matrix --strategy orbgap --pairs ES/USD,MGC/USD --timeframes 15m`: či smer gapu
drží aj na S&P 500 (podobný trh) a nedrží na zlate (iný otvárací mechanizmus), čo by potvrdilo, že je to jav
amerického otvorenia, nie MNQ. `cli sweep` cez `rr` 0,25–0,5 a `gapMinAtr` 0–0,3 na všetkých piatich oknách: ak susedné
hodnoty dajú PF 1,3–1,6 v každom roku, defaulty sú plató; ak jeden bod vyčnieva, je to šťastie. Na jednom okne
porovnať náklady 2 ticky na stranu namiesto 1,5: ak PF spadne pod 1,2, stratégia je príliš citlivá na plnenie.

**5. Je to použiteľné?** **Áno**, ako stratégia s vysokou úspešnosťou a malým, ale stabilným ziskom: okolo
3 000 $ za rok pri riziku 500 $ na obchod, max. drawdown v bootstrape medián 11 %, 95. percentil 20 % pri účte
10 000. Na samostatné bohatnutie je to málo; ako doplnok ku stratégiám s iným rozložením (NOA, TKS) na prop účte
s denným limitom dáva zmysel. Cieľ zadania PF nad 1,6 splnila za celé obdobie 2019–2026, nie v každom roku.

**6. Čo by som pridal.** Druhý cieľ: polovicu pozície zavrieť na 0,33 R a zvyšok nechať bežať na stope posunutom
na vstup do konca dňa. Silné prerazenia v smere gapu idú často ďaleko a dnes ich stratégia celé nechá tak; malý
cieľ by ostal pre úspešnosť a beh by zdvihol priemernú výhru. Treba to overiť na všetkých oknách, nie len na
silných rokoch.

<!-- POSUDOK KONIEC -->
