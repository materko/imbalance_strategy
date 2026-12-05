# Hypotéza `mnq-vwapdrift`

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Drift VWAP Pullback podľa videa (`ruleSet` = video) na MNQ. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B, podklad A `.nightsearch/kritika/78_A_kandidati.md`),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil
(`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie
používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Keď sa cena za prvú hodinu pohne v jednom smere a VWAP (15m, kotva 9:30 NY) rastie/klesá s ňou, deň má smer; prvá
sviečka proti trendu (pullback) je lacný vstup do pokračovania s pevným stopom a cieľom v bodoch.

## Zdroj
Video (pravidlá „VWAP Session 1.0“ na NQ: trend 0,1 % za hodinu, VWAP z 15m, prvá hodina bez obchodu, stop 80 bodov,
cieľ long 40 / short 50, najviac 2 straty za deň), prepis „presne podľa videa“ commit `4636a1312` (2. 10. 2026).

## Domovský trh (krok 3a.6, A2)
**MNQ (NQ) — dôkaz áno (git + video):** `vwapdrift/config.py` r. 243 „video na NQ: long 80 na 40, short 80 na 50“,
commit `4636a1312`. Predvolené hodnoty sa od `4636a1312` nezmenili (len vypnuté vrstvy). Body ostávajú ako v kóde.

## Štúdie a výskumy
Hypotéza nevychádza zo žiadnej štúdie. MNQ 2019–2026 videla štúdia Nasdaq aj klzáky; trezor B MNQ je vyčerpaný
(k0 165). N rodiny = 139 (`legacy-vwapdrift.jsonl`, dolný odhad, A14) — zahŕňa aj staršiu rekonštrukciu `custom`
(`54b2a0045` … `5cd5229f4`).

## Východisko (krok 3a.1)
`tradebot/strategies/vwapdrift/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `vwapdrift/configs/ZAKLAD_MNQ.json` 6ca0d3df059896cdcaa76a65690607251c8594c6; `vwapdrift/config.py` blob 40bf937fc5915ed34bb10cf453f528ff9dc4d263; `vwapdrift/engine.py` blob 7701ab28477ff2ba7cb0c0d168eab02a36534467
(posledný commit 4636a1312). Hlavička pripína HEAD 6393e7723; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ, body MNQ = abs v jednotke poľa):
1. `timeframe` {3m, **5m**};
2. `slPointsLong` 60–100 abs, krok 10 (**80**);
3. `slPointsShort` = `slPointsLong` (ladí sa spolu, v registri samostatné pole; **80**);
4. `tpPointsLong` 40–80 abs, krok 10 (**40**);
5. `tpPointsShort` 40–80 abs, krok 10 (**50**).
Väzba RR (predvoľby používateľa, RR nikdy pod 0,5): konfigurácia s tp / sl < 0,5 alebo > 2,0 sa nespúšťa a do rozpočtu
sa nepočíta (napr. sl 100 a tp 40). `trendMovePct` a `maxLossesPerDay` sú pevné (návrh A ich mal voľné — so spojeným SL
by voľných bolo 6).

Rozpočet (§2, A17): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-vwapdrift --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`). Roky 2019 a 2022 pomerne. WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A len kontrola (`--year-a`).

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica (žiadna sa nezmierňuje):
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L (C# port stratégia nemá);
- krok 3: ZAKLAD na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌;
- krok 4: ≥ 75 obchodov v **každom** roku L (neúplný rok pomerne), kandidát PF na L ≥ 1,25 a žiadny rok L pod 0,95;
  cieľ hľadania `break_even` (alebo PF a najhorší rok), nikdy WR;
- krok 5 plató: každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF, minimum
  ≥ 0,70; vyberá sa stred plató;
- krok 6 WF V2 18/6 na L (raz): `wf_pf_min` = 1,15, `wfe_min` = 0,5, `wf_positive_min` = 0,75;
- krok 7: `dsr_neff_min` = 0,95, `dsr_n_min` = 0,50 (N = N rodiny z `legacy-*.jsonl` + všetky pokusy tejto hypotézy),
  `pbo_max` = 0,20, `pf_haircut_min` = 1,10, `sortino_min` = 1,0 (z WF OOS); break-even ≥ 2× náklad §3;
- krok 8c: na L ES (`--other-market MNQ`), bodové polia prepočítané pomerom ATR ES/MNQ 0,239601 (krok 3a.5, ticky ES, zaokrúhlenie > 50 % zapísať), ostatné bez zmeny: PF ≥ 0,95, inak ❌;
- krok 8 trezor B MNQ (raz, zámok): t ≥ t_req pre k pri otvorení (dnes k0 = 165 → t_req ≈ 3,61; každá ďalšia
  otvorená hypotéza trhu ho zvyšuje), `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 /
  `vault_trades_green` = 200;
- krok 9 na L: 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily ATR(20): žiadny pod 0,90
  a žiadny nenesie > 60 % zisku;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí sviečky pullbacku (`entryMode` = close, `entryOrderType` = market),
**bez** potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`ruleSet` = video, `trendMovePct` = 0,1, `trendLookbackMinutes` = 60, `vwapRisePeriods` = 1, `maxLossesPerDay` = 2,
`sessionStartH` = 9, `sessionStartM` = 30, `sessionEndH` = 15, `sessionEndM` = 55, `weekdaysOnly` = true, `vwapAnchor`
= ny_open, `vwapPeriod` = 15, `tradeDirection` = both, `entryMode` = close, `entryDelayMinutes` = 60,
`entryWindowMinutes` = 360, `maxTradesPerDay` = 4, `closeAtSessionEnd` = false (odchýlka, pozri nižšie), `riskDollar` = 100, `tickDollarValue`,
`legacyPineSizing` = false, `minSlDistance` = 0, `entryOrderType`, `entryConfirm`, `trendFilter`, `volFilter`,
`spikeFilter`; polia režimu `custom` (`driftBars`, `driftMinAtr`, `awayAtr`, `touchTolAtr`, `failCloseAtr`, `slMode`,
`slBufferAtr`, `slAtr`, `rrRatio` …) sa pri `ruleSet` = video nepoužívajú.
Používateľ 5. 12. 2026 nepovolil: **`closeAtSessionEnd` = false** je zapísaná odchýlka od ZAKLADu pred prvým behom (predvoľby testov „bez konca seansy“). Trailing ostáva vypnutý.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Na brány a stav
to vplyv nemá, je to len označenie. Pri k ≈ 165 chce trezor B t ≈ 3,6 (PF ≳ 1,65 pri ~210 obchodoch) — realistický strop 🟡.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
