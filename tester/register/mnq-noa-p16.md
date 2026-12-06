# Hypotéza `mnq-noa-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-noa`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NOA 1.0 (Noise Area, Concretum) (Python predloha `noa`) na MNQ. Krok 3a (nová hypotéza s ladením) podľa **§15.1** (súhlas používateľa 6. 12. 2026). Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/102_B_hlavicky_legacy1.md`),
kontrola C, schvaľuje používateľ. Rodina je legacy (profil vo webapp k 26. 11. 2026, `tester/register/legacy-noa.md`, krok 10); legacy profily ostávajú **len krokom 10**
a ich výsledok je informácia, nikdy stred ani kandidát (3a.4). Toto je iná hypotéza s vlastným registrom, od ZAKLADu.*

## Dôvod edge
Únik ceny z pásma bežného šumu (priemerný pohyb od open v tej istej minúte za N dní) značí nerovnováhu dopytu, ktorá intradenne pokračuje (momentum; Zarattini–Aziz–Barbon 2024, Concretum, SPY).

## Zdroj
Práca Zarattini, Aziz, Barbon (2024) „Beat the Market…“ (SPY), port commit `ba5b5c371` (16. 10. 2026), `noa/config.py` r. 1–12.

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu (§15.1):** `ba5b5c371` pridal len profily `noa/configs/mnq_databento_1m.json` a `…_5m.json`. Zdroj práce je SPY (S&P 500) → ES je samostatná hypotéza `es-noa` (104_A bod 5). Prahy v % → nič sa neprepočítava.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **110 599** (`legacy-noa.jsonl`, kľúče noa, noanet, noaneteod, noabtc…, noaes…, noamgc…, noamym…). Príbuzná myšlienka (pásmo šumu): `sigma` 62 958 a `voltbreak` 11 537 sú s `noa` v jednom klastri k_eff B MNQ — ak ich C uzná za tú istú myšlienku, N = 185 094. Kľúč `noa` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-noa`, `legacy-sigma`, `legacy-voltbreak`
- Príbuzné hypotézy (§15): `mnq-sigma`, `mnq-voltbreak`, `es-noa`, `noa-clanok`, `mnq-noa`
- `noa-clanok` (publikovaná konfigurácia = tento ZAKLAD) 5. 12. 2026 neprešla T6 (❌, MNQ 6/2024–9/2026, PF 1,10, t 0,72) — rok A MNQ je pre ňu už videný.
- Pásmo šumu (104_A bod 3): `noa` + `sigma` + `voltbreak` sú jedna myšlienka (jeden klaster k_eff B MNQ) → N rodín = **185 094** + pokusy príbuzných hypotéz.

## Východisko (krok 3a.1)
`tradebot/strategies/noa/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `noa/configs/ZAKLAD_MNQ.json` 8ce13a442c7697fa98792938f33e4c5fbca3c335; `noa/config.py` blob 4039aa7e732b4adca407cf524e2621a7d6cceb0c; `noa/engine.py` blob abdea94b09c5b1666a4e2e9a6056ceed59841b6c
(posledný commit config/engine ba5b5c371). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {3m, **5m**} (`checkEvery` musí byť násobkom TF);
2. `lookbackDays` 7–21, krok 7 (**14**);
3. `volMult` 0,8–1,4, krok 0,1 (**1,0**);
4. `checkEvery` {15, **30**, 60};
5. `hardStopPct` 0,5–1,25 pct, krok 0,25 (**1,0**; jediný pevný stop, 1 % ≈ 80–168 b MNQ na L; horný kraj 1,25, aby 1 kontrakt pri `fixedQty` = false neprekročil 500 $).
Cieľ (TP) predloha nemá — výstup len na kontrolách pod/nad hranicou pásma; RR nie je pole, pravidlo RR 0,5–2,0 sa tu nedá uplatniť a **pre túto hypotézu neplatí** (rozhodnutie 6. 12. 2026, 104_A bod 4); koniec seansy 16:00 ako jediný výstup okrem pásma je prijatý (Concretum je intradenná z definície). `maxTradesPerDay` 10 a `lastEntryMin` 360 pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-noa --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`gapAdjust` = true, `lastEntryMin` = 360, `maxTradesPerDay` = 10, `tradeDirection` = Both, `weekdaysOnly` = true, `fixedQty` = false (odchýlka, veľkosť z `riskDollar` 500 $), `legacyPineSizing` = false, `leverage` = 1. Koniec seansy 16:00 NY je v kóde bez prepínača (`noa/engine.py` r. 126, C# `NoaEngine.cs` r. 228) — hlavička ho **výslovne povoľuje** ako logiku hypotézy (§0, 3a.6), lebo predloha iný výstup okrem kontroly pásma nemá.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100; s odchýlkou `fixedQty` = false je to skutočná veľkosť pozície (riziko 500 $ na stope)
- `fixedQty` = false — rozhodnutie používateľa 6. 12. 2026 (104_A bod 2): 500 $ na obchod naozaj, nie 1 kontrakt; ZAKLAD true. Skutočný stop: jediný pevný stop `hardStopPct` (`noa/engine.py` r. 168): mriežka 0,5–1,25 % → pri najvyššej cene L (~16 765 b, 11/2021) 1,25 % = 210 b = 419 $ ≤ 500 $ → nič sa nezahodí (1,5 % by dalo 503 $, preto je horný kraj 1,25)
- `trailVwap` = false — predvoľby testov „bez trailingu“ (§0, 3a.6): výstup cez VWAP je posúvaný stop; ostáva výstup pod/nad hranicou pásma

Kontrolný beh sizingu 102_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`, strop rizika vypnutý): nebol (ZAKLAD mal `fixedQty` = true); najväčší SL mriežky je overený vyššie pri odchýlke `fixedQty`. Nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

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
