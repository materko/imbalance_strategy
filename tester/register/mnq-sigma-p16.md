# Hypotéza `mnq-sigma-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-sigma`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*SIGMA BREAKOUT 1.0 (roboquant šablóna 4) (Python predloha `sigma`) na MNQ. Krok 3a (nová hypotéza s ladením) podľa **§15.1** (súhlas používateľa 6. 12. 2026). Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/102_B_hlavicky_legacy1.md`),
kontrola C, schvaľuje používateľ. Rodina je legacy (profil vo webapp k 26. 11. 2026, `tester/register/legacy-sigma.md`, krok 10); legacy profily ostávajú **len krokom 10**
a ich výsledok je informácia, nikdy stred ani kandidát (3a.4). Toto je iná hypotéza s vlastným registrom, od ZAKLADu.*

## Dôvod edge
Zavretie za pásmom ref ± k × sigma (priemerný pohyb od open RTH v tej istej minúte za N dní) značí intradenné momentum; opačný prieraz pozíciu otočí.

## Zdroj
roboquant šablóna 4 (Sigma Breakout), port commit `ac6fc88e3` (31. 10. 2026), `sigma/config.py` r. 1–7.

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu (§15.1):** `ac6fc88e3` dal kľúču `sigma` jediný profil `sigma/configs/mnq_databento_5m.json` (ES a MGC ako samostatné kópie `sigmaes`, `sigmamgc`). Šablóna trh neuvádza → bez bonusu (§15.2). Prahy v sigma / % → nič sa neprepočítava.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **62 958** (`legacy-sigma.jsonl`, kľúče sigma, sigmanet, sigmaes, sigmamgc…, sigmamym…). V jednom klastri k_eff B MNQ s `noa` (tá istá myšlienka pásma šumu — ak ju C uzná, N = 185 094 spolu s `noa` a `voltbreak`). Kľúč `sigma` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-noa`, `legacy-sigma`, `legacy-voltbreak`
- Príbuzné hypotézy (§15): `mnq-noa`, `mnq-voltbreak`, `es-noa`, `mnq-sigma`
- Pásmo šumu (104_A bod 3): `noa` + `sigma` + `voltbreak` sú jedna myšlienka (jeden klaster k_eff B MNQ) → N rodín = **185 094** + pokusy príbuzných hypotéz.

## Východisko (krok 3a.1)
`tradebot/strategies/sigma/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `sigma/configs/ZAKLAD_MNQ.json` 9050afb479d3336559b976691f3cabc50ca19c35; `sigma/config.py` blob 483efb99b33d4df5296c69028def81840c0b7521; `sigma/engine.py` blob 394fdf08308bada21207c9a8672807b443f52ce3
(posledný commit config/engine ac6fc88e3). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {3m, **5m**};
2. `nSigmaDays` 7–21, krok 7 (**14**);
3. `bandMult` 0,75–1,5, krok 0,25 (**1,0**);
4. `useVwap` {**false**, true};
5. `slPct` 0,0–1,0 pct, krok 0,25 (**0**; 0 = poistka 10 %).
Cieľ predloha nemá (výstup otočením alebo o 16:00) — RR nie je pole, pravidlo RR 0,5–2,0 sa nedá uplatniť a **pre túto hypotézu neplatí** (rozhodnutie 6. 12. 2026, 104_A bod 4); koniec seansy (`useCloseAtEnd`) ako jediný výstup okrem otočenia je prijatý.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-sigma --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026) a §14,
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 61 (`vaults.json`, 5. 12. 2026); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

**`fixedQty` = true ostáva (104_A bod 2, rozhodnutie 6. 12. 2026):** pri `slPct` 0 (stred mriežky) nie je stop, výstup len otočením alebo koncom seansy — riadenie rizikom 500 $ by dalo nedefinovaný počet kontraktov (0 alebo podlaha), preto 1 kontrakt; 500 $ na obchod tu neplatí doslova.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`useCloseAtEnd` = true **výslovne povolené** (§0, 3a.6): je to jediný výstup predlohy okrem otočenia — bez neho a pri `slPct` 0 by obchod nemal výstup. `fixedQty` = true, `legacyPineSizing` = false, `leverage` = 1. Odchýlky od ZAKLADu nie sú (ZAKLAD má `riskDollar` 500) — časť „## Odchýlky od ZAKLADu“ preto chýba.

Kontrolný beh sizingu 102_B (história webapp, poznámka „B hlavička: kontrola sizingu“): nebol — `fixedQty` = true (1 kontrakt) a ZAKLAD má `riskDollar` 500 (nie odchýlka).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč
rodiny je v `k0` trezoru B MNQ (`vaults.json`, rodina trezor už videla, §1 „Dnešné stratégie“) → aj preto najviac 🟡,
✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
