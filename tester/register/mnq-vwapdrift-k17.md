# Hypotéza `mnq-vwapdrift-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `mnq-vwapdrift-r2-p16`; `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*VWAP Session 1.0 (kľúč `vwapdrift`) na MNQ. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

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
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`mnq-vwapdrift-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Hypotéza nevychádza zo štúdie; štúdia trhu MNQ v §1 nie je uvedená v zdrojovej hlavičke.

## Východisko (krok 3a.1)
`tradebot/strategies/vwapdrift/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu kľúča `vwapdrift`), git blob `vwapdrift/configs/ZAKLAD_MNQ.json` 6ca0d3df059896cdcaa76a65690607251c8594c6; `vwapdrift/config.py` blob 40bf937fc5915ed34bb10cf453f528ff9dc4d263; `vwapdrift/engine.py` blob 7701ab28477ff2ba7cb0c0d168eab02a36534467.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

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

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis mnq-vwapdrift-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

Zmienky o 500 $ / 250 $ / `riskDollar` v texte mriežky sú z predošlého kola; pri teste platí 1000 $ na obchod (§17) — rozsahy sa tým nemenia.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status mnq-vwapdrift-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = len pokusy tejto
  hypotézy — bez rodín, rozhodnutie používateľa 10. 12. 2026), PBO, haircut, break-even (≥ 2× náklad §3), test proti
  náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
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
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.
Pre toto kolo (k17) platí časť „## Odchýlky od ZAKLADu“ nižšie (automat z nej robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `closeAtSessionEnd` = false — ako v `mnq-vwapdrift`, predvoľby „bez konca seansy“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú, s poznámkou **„najviac 🟡: kľúč je v `k0` trezoru B MNQ (trezor ho videl, §1)“**; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime MNQ`.
