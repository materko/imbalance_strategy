# Hypotéza `es-noa-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `es-noa`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NOA 1.0 (Noise Area, Concretum) (Python predloha `noa`) na ES. Krok 3a (nová hypotéza s ladením) podľa **§15.1** (súhlas používateľa 6. 12. 2026). Návrh 6. 12. 2026 (agent B, 104_A bod 5, `.nightsearch/kritika/103_B_hlavicky_ostatne.md` „Kolo 2“),
kontrola C, schvaľuje používateľ. Rodina je legacy (profil vo webapp k 26. 11. 2026, `tester/register/legacy-noa.md`, krok 10); legacy profily ostávajú **len krokom 10**
a ich výsledok je informácia, nikdy stred ani kandidát (3a.4). Toto je iná hypotéza s vlastným registrom, od ZAKLADu; súbežná s `mnq-noa` (iný trh, iný trezor).*

## Dôvod edge
Únik ceny z pásma bežného šumu (priemerný pohyb od open v tej istej minúte za N dní) značí nerovnováhu dopytu, ktorá intradenne pokračuje (momentum; Zarattini–Aziz–Barbon 2024, Concretum, SPY).

## Zdroj
Práca Zarattini, Aziz, Barbon (2024) „Beat the Market…“ (SPY), port commit `ba5b5c371` (16. 10. 2026), `noa/config.py` r. 1–12.

## Domovský trh (krok 3a.6)
**ES — zdroj práce (§15.1, 104_A bod 5):** Zarattini–Aziz–Barbon (2024) testovali SPY (S&P 500) → ES je podklad zdroja. Git dal prvé profily MNQ (`ba5b5c371`, preto existuje aj `mnq-noa`); ES je druhá samostatná hypotéza; trezor B ES však pre NOA čistý nie je — §1 smernice vylučuje `noaes` (článok NOA videl SPY 2007–2024, teda aj ES 2010–2014). Prahy v % → nič sa neprepočítava.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **110 599** (`legacy-noa.jsonl`, kľúče noa, noanet, noaneteod, noabtc…, noaes… (1 + 1 beh), noamgc…, noamym…). Kľúče `noa*` **nie sú v `k0` trezoru B ES** (`vaults.json`: ibsentryesnet, nyvaesnet, orbnet) → trezor ES 2010–2014 rodina nevidela.
- N rodiny (§15): `legacy-noa`, `legacy-sigma`, `legacy-voltbreak`
- Príbuzné hypotézy (§15): `mnq-noa`, `mnq-sigma`, `mnq-voltbreak`, `noa-clanok`, `es-noa`
- `noa-clanok` (publikovaná konfigurácia = tento ZAKLAD) 5. 12. 2026 neprešla T6 (❌, MNQ 6/2024–9/2026, PF 1,10, t 0,72) — rok A MNQ je pre ňu už videný.
- Pásmo šumu (104_A bod 3): `noa` + `sigma` + `voltbreak` sú jedna myšlienka → N rodín = **185 094** + pokusy príbuzných hypotéz (vrátane `mnq-noa`).

## Východisko (krok 3a.1)
`tradebot/strategies/noa/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `noa/configs/ZAKLAD_ES.json` 2028342bb2e390f1006bf715fe426b964d8c9d60; `noa/config.py` blob 4039aa7e732b4adca407cf524e2621a7d6cceb0c; `noa/engine.py` blob abdea94b09c5b1666a4e2e9a6056ceed59841b6c
(posledný commit config/engine ba5b5c371). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {3m, **5m**} (`checkEvery` musí byť násobkom TF);
2. `lookbackDays` 7–21, krok 7 (**14**);
3. `volMult` 0,8–1,4, krok 0,1 (**1,0**);
4. `checkEvery` {15, **30**, 60};
5. `hardStopPct` 0,5–1,5 pct, krok 0,25 (**1,0**; jediný pevný stop, 1 % ≈ 19–67 b ES na L).
Cieľ (TP) predloha nemá — výstup len na kontrolách pod/nad hranicou pásma; RR nie je pole, pravidlo RR 0,5–2,0 sa tu nedá uplatniť a **pre túto hypotézu neplatí** (rozhodnutie 6. 12. 2026, 104_A bod 4); koniec seansy 16:00 ako jediný výstup okrem pásma je prijatý (Concretum je intradenná z definície). `maxTradesPerDay` 10 a `lastEntryMin` 360 pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-noa --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B ES 2010-06-06 – 2014-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 11 (`vaults.json`, 5. 12. 2026; táto hypotéza ho zvýši na 12); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`gapAdjust` = true, `lastEntryMin` = 360, `maxTradesPerDay` = 10, `tradeDirection` = Both, `weekdaysOnly` = true, `fixedQty` = true (1 kontrakt ES; dôvod v „## Odchýlky od ZAKLADu“), `legacyPineSizing` = false, `leverage` = 1. Koniec seansy 16:00 NY je v kóde bez prepínača (`noa/engine.py` r. 126, C# `NoaEngine.cs` r. 228) — hlavička ho **výslovne povoľuje** ako logiku hypotézy (§0, 3a.6, 104_A bod 4), lebo predloha iný výstup okrem kontroly pásma nemá; pravidlo RR 0,5–2,0 pre túto hypotézu neplatí (cieľ nie je pole).
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100; pri `fixedQty` = true len formálne
- `trailVwap` = false — predvoľby testov „bez trailingu“ (§0, 3a.6): výstup cez VWAP je posúvaný stop; ostáva výstup pod/nad hranicou pásma

**`fixedQty` = true ostáva (104_A bod 2):** ES má bod 50 $ a najmenej 1 kontrakt (MES dáta nemáme); stop `hardStopPct` 0,5–1,5 % je na L 10–100 b = 500–5 000 $ na 1 kontrakt, pri strede 1 % 950–3 350 $ → pri `fixedQty` = false by strop rizika 500 $ zahodil takmer všetky obchody. Hypotéza sa preto testuje s 1 kontraktom ES (riziko na obchod nad 500 $); 500 $ na obchod tu doslova neplatí. Kontrolný beh nebol (počet z rizika nevzniká).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Domov zo zdroja (SPY), ale článok NOA videl SPY 2007–2024 (§1 r. 127, `noaes` vylúčené) → trezor B ES je pre NOA videný: **najviac 🟡, ✅ len cez trezor C** (rovnako ako `mnq-noa`). Výsledky sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou „1 kontrakt ES, riziko na obchod nad 500 $“.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
