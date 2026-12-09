# Hypotéza `mgc-noa`

*Návrh 7. 12. 2026 na pokyn používateľa: legacy profil `PRESIEL_SMERNICAMI_NOA_1_0_MGC_1` (`noamgcnet`) mal pri informačnom behu na L MGC PF 1,39 (216 obchodov, riziko 1000 $), ale krok 10 ho nepustil (konfigurácia nie je v hlavičke `legacy-noa`, verdikt ❌ zo 4. 12. „staré roky PF < 1“). Doplniť ju do `legacy-noa` po prvom behu nejde (zmena = nová hypotéza), preto NOA na MGC ide ako nová hypotéza s ladením od ZAKLAD_MGC (§15). Hlavička je inak zhodná s `mnq-noa-p16`.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NOA 1.0 (Noise Area, Concretum) (Python predloha `noa`) na MGC. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh Claude 7. 12. 2026, schvaľuje používateľ.*

## Dôvod edge
Únik ceny z pásma bežného šumu (priemerný pohyb od open v tej istej minúte za N dní) značí nerovnováhu dopytu, ktorá intradenne pokračuje (momentum; Zarattini–Aziz–Barbon 2024, Concretum, SPY). Na zlate sa to overuje ako prenos myšlienky na iný trh.

## Zdroj
Práca Zarattini, Aziz, Barbon (2024) „Beat the Market…“ (SPY), port commit `ba5b5c371` (16. 10. 2026), `noa/config.py` r. 1–12.

## Domovský trh (krok 3a.6)
**MGC nie je domovský trh** (`ba5b5c371` pridal len profily MNQ, zdroj je SPY). MGC je samostatná hypotéza ako `es-noa`. Prahy v % → nič sa neprepočítava (`ZAKLAD_MGC._comment`: bez bodových polí).

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **110 599** (`legacy-noa.jsonl`, kľúče noa, noanet, noaneteod, noabtc…, noaes…, noamgc…, noamym…). Legacy profil NOA MGC bol ladený na oknách od 10/2021 — **L MGC (2023–2025) videl celé** a staré roky MGC (trezor B) mali PF < 1 (verdikt `legacy-noa` 4. 12. 2026). Pásmo šumu: `noa` + `sigma` + `voltbreak` sú jedna myšlienka (104_A bod 3).
- N rodiny (§15): `legacy-noa`, `legacy-sigma`, `legacy-voltbreak`
- Príbuzné hypotézy (§15): `mnq-noa`, `mnq-noa-p16`, `es-noa`, `es-noa-p16`, `noa-clanok`, `mnq-sigma`, `mnq-voltbreak`

## Východisko (krok 3a.1)
`tradebot/strategies/noa/configs/ZAKLAD_MGC.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `noa/configs/ZAKLAD_MGC.json` 982c5fbabf83f0690341902c25472b4d560317f2; `noa/config.py` blob 4039aa7e732b4adca407cf524e2621a7d6cceb0c; `noa/engine.py` blob abdea94b09c5b1666a4e2e9a6056ceed59841b6c
(posledný commit config/engine ba5b5c371). Hlavička pripína HEAD c54e13fbe; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MGC):
1. `timeframe` {3m, **5m**} (`checkEvery` musí byť násobkom TF);
2. `lookbackDays` 7–21, krok 7 (**14**);
3. `volMult` 0,7–1,4, krok 0,1 (**1,0**; dolný kraj 0,7 pokrýva legacy 0,75);
4. `checkEvery` {15, **30**, 60};
5. `hardStopPct` 0,5–1,25 pct, krok 0,25 (**1,0**; jediný pevný stop; pri najvyššej cene L ~3 600 $ 1,25 % = 45 $ = 450 $ na 1 kontrakt MGC ≤ 1000 $ → sizing nič nezahodí).
Cieľ (TP) predloha nemá — výstup len na kontrolách pod/nad hranicou pásma; RR nie je pole, pravidlo RR 0,5–2,0 sa tu nedá uplatniť a **pre túto hypotézu neplatí** (ako `mnq-noa`, 104_A bod 4); koniec seansy 16:00 ako jediný výstup okrem pásma je prijatý (Concretum je intradenná z definície). `maxTradesPerDay` 10 a `lastEntryMin` 360 pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mgc-noa --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MGC (Databento `mgc_databento`).

## Obdobie L
MGC L 2023-01-01 – 2025-09-03 (§1; `--timerange 20230101-20250904`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2020-01-01 – 2022-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12; 2025 (8 mes.) pomerne);
  kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (3 roky L → 2); cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MGC 2020-01-01 – 2022-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 50 (`vaults.json`; trezor otvorený SPRÁVAMI); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): MGC nemá príbuzný trh v archíve (SI chýba) → automat 8c preskočí, najviac 🟡;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false). Legacy profil MGC mal limit 75 %, potvrdenie `any` a trend EMA 200 na 15m — tie sa **neprenášajú** (boli vybrané na dátach L).

## Pevné parametre
`gapAdjust` = true, `lastEntryMin` = 360, `maxTradesPerDay` = 10, `tradeDirection` = Both, `weekdaysOnly` = true, `fixedQty` = false (odchýlka, veľkosť z rizika), `legacyPineSizing` = false, `leverage` = 1. Riziko na obchod 1000 $ dáva pri teste §17 (fill v2) automaticky. Koniec seansy 16:00 NY je v kóde bez prepínača (`noa/engine.py` r. 126, C# `NoaEngine.cs` r. 228) — hlavička ho **výslovne povoľuje** ako logiku hypotézy (§0, 3a.6).
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `fixedQty` = false — rozhodnutie používateľa 6. 12. 2026 (104_A bod 2, rovnako ako `mnq-noa-p16`): veľkosť z rizika, nie 1 kontrakt; ZAKLAD true
- `trailVwap` = false — predvoľby testov „bez trailingu“ (§0, 3a.6): výstup cez VWAP je posúvaný stop; ostáva výstup pod/nad hranicou pásma

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Najviac 🟡: trezor B MGC otvorili SPRÁVY a legacy NOA MGC už staré roky MGC videla (PF < 1); ✅ len cez trezor C. 8c preskočené (SI chýba).

## Iný režim
- režim MGC: iný (štvrťroky mimo IQR L 1.1213–1.2651 %: 2020Q2, 2020Q3, 2020Q4, 2021Q1, 2021Q3, 2021Q4, 2022Q1, 2022Q2, 2022Q4; pokles B 21.6 % / L 10.9 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
