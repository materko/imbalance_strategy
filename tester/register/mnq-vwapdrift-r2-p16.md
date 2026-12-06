# Hypotéza `mnq-vwapdrift-r2-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-vwapdrift-r2`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Drift VWAP Pullback podľa videa (`ruleSet` = video) na MNQ — opakovanie s opraveným `riskDollar`. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Náhrada hypotézy `mnq-vwapdrift` (hlavička commit `8b97a0c1f` sa nemení). Pôvodný test bol neplatný: krok 3 (automat, `794ab1e5b`, `c28f97307`) dal 0 obchodov na celom L a stav ❌ (robust) — `slPoints` 80 × 2 $/bod = 160 $ > `riskDollar` 100, `tradebot/core/entry_sizing.py` `_size` zahodil všetky signály (neplatný test, nie dôkaz). Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Keď sa cena za prvú hodinu pohne v jednom smere a VWAP (15m, kotva 9:30 NY) rastie/klesá s ňou, deň má smer; prvá
sviečka proti trendu (pullback) je lacný vstup do pokračovania s pevným stopom a cieľom v bodoch.

## Zdroj
Video (pravidlá „VWAP Session 1.0“ na NQ: trend 0,1 % za hodinu, VWAP z 15m, prvá hodina bez obchodu, stop 80 bodov,
cieľ long 40 / short 50, najviac 2 straty za deň), prepis commit `4636a1312` (2. 10. 2026). Pôvodná hypotéza:
`tester/register/mnq-vwapdrift.md`.

## Domovský trh (krok 3a.6)
**MNQ (NQ) — dôkaz áno (git + video)** (prevzaté z `mnq-vwapdrift`): `vwapdrift/config.py` r. 243 „video na NQ: long 80
na 40, short 80 na 50“, commit `4636a1312`. Body ostávajú ako v kóde.

## Štúdie a výskumy
- N rodiny (§15): `legacy-vwapdrift`
- Príbuzné hypotézy (§15): `mnq-vwapdrift-r2`, `mnq-vwapdrift`
Hypotéza nevychádza zo štúdie. N rodiny = 139 (`legacy-vwapdrift.jsonl`, dolný odhad, A14) + **pokusy pôvodnej hypotézy
`mnq-vwapdrift`** (`tester/register/mnq-vwapdrift.jsonl`, 4 riadky k 5. 12. 2026: krok 1, robust s 0 obchodmi, 2× stav) —
rátajú sa do N tejto hypotézy. Kľúč `vwapdrift` je v `k0` trezoru B MNQ (rodina trezor videla).

## Východisko (krok 3a.1)
`tradebot/strategies/vwapdrift/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `vwapdrift/configs/ZAKLAD_MNQ.json` 6ca0d3df059896cdcaa76a65690607251c8594c6; `vwapdrift/config.py` blob 40bf937fc5915ed34bb10cf453f528ff9dc4d263; `vwapdrift/engine.py` blob 7701ab28477ff2ba7cb0c0d168eab02a36534467
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ, body MNQ = abs v jednotke poľa; mriežka zhodná s `mnq-vwapdrift`):
1. `timeframe` {3m, **5m**};
2. `slPointsLong` 60–100 abs, krok 10 (**80**);
3. `slPointsShort` = `slPointsLong` (ladí sa spolu, v registri samostatné pole; **80**);
4. `tpPointsLong` 40–80 abs, krok 10 (**40**);
5. `tpPointsShort` 40–80 abs, krok 10 (**50**).
Väzba RR (predvoľby používateľa, RR nikdy pod 0,5): konfigurácia s tp / sl < 0,5 alebo > 2,0 sa nespúšťa a do rozpočtu
sa nepočíta (napr. sl 100 a tp 40). `trendMovePct` a `maxLossesPerDay` sú pevné.
Sizing: najväčší SL mriežky 100 b × 2 $ = 200 $ ≤ `riskDollar` 500 $ → žiadny signál sa nezahodí (+ sklz fill v2 v rezerve).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-vwapdrift-r2 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky/rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 139 + pokusy `mnq-vwapdrift` + všetky pokusy tejto hypotézy), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k0 = 164 (k_eff MNQ zatiaľ necommitnuté → platí k); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí sviečky pullbacku (`entryMode` = close, `entryOrderType` = market),
**bez** potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`ruleSet` = video, `trendMovePct` = 0,1, `trendLookbackMinutes` = 60, `vwapRisePeriods` = 1, `maxLossesPerDay` = 2,
`sessionStartH` = 9, `sessionStartM` = 30, `sessionEndH` = 15, `sessionEndM` = 55, `weekdaysOnly` = true, `vwapAnchor`
= ny_open, `vwapPeriod` = 15, `tradeDirection` = both, `entryDelayMinutes` = 60, `entryWindowMinutes` = 360,
`maxTradesPerDay` = 4, `tickDollarValue`, `legacyPineSizing` = false, `minSlDistance` = 0; polia režimu `custom` sa pri
`ruleSet` = video nepoužívajú. Trailing ostáva vypnutý.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100 zahodil 100 % signálov; najväčší SL mriežky 100 b × 2 $ = 200 $ ≤ 500 $
- `closeAtSessionEnd` = false — ako v `mnq-vwapdrift`, predvoľby „bez konca seansy“ (§0)

Kontrolný beh sizingu 92_B nebol (SL je pevný v bodoch, najväčší SL mriežky je známy); žiadny beh tejto rodiny pred hlavičkou v kole 92_B.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč
rodiny je v `k0` trezoru B MNQ (`vaults.json`, rodina trezor už videla, §1 „Dnešné stratégie“) → aj preto najviac 🟡,
✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
