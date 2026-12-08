# Hypotéza `btc-noa`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-noa-p16` pre trh BTC. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-noa-p16`, stredy mriežky = ZAKLAD_BTC (cenové polia prepočítané pomerom ZAKLAD_BTC / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NOA 1.0 (Noise Area, Concretum) (Python predloha `noa`) na BTC. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Únik ceny z pásma bežného šumu (priemerný pohyb od open v tej istej minúte za N dní) značí nerovnováhu dopytu, ktorá intradenne pokračuje (momentum; Zarattini–Aziz–Barbon 2024, Concretum, SPY).

Na BTC sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-noa-p16`).

## Zdroj
Práca Zarattini, Aziz, Barbon (2024) „Beat the Market…“ (SPY), port commit `ba5b5c371` (16. 10. 2026), `noa/config.py` r. 1–12.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-noa-p16`: **MNQ — dôkaz z gitu (§15.1):** `ba5b5c371` pridal len profily `noa/configs/mnq_databento_1m.json` a `…_5m.json`. Zdroj práce je SPY (S&P 500) → ES je samostatná hypotéza `es-noa` (104_A bod 5). Prahy v % → nič sa neprepočítava.

**BTC nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_BTC` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_BTC.

## Štúdie a výskumy
Prevzaté z `mnq-noa-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **110 599** (`legacy-noa.jsonl`, kľúče noa, noanet, noaneteod, noabtc…, noaes…, noamgc…, noamym…). Príbuzná myšlienka (pásmo šumu): `sigma` 62 958 a `voltbreak` 11 537 sú s `noa` v jednom klastri k_eff B MNQ — ak ich C uzná za tú istú myšlienku, N = 185 094. Kľúč `noa` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-noa`, `legacy-sigma`, `legacy-voltbreak`
- Príbuzné hypotézy (§15): `es-noa`, `mnq-noa`, `mnq-noa-p16`, `mnq-sigma`, `mnq-voltbreak`, `noa-clanok`

## Východisko (krok 3a.1)
`tradebot/strategies/noa/configs/ZAKLAD_BTC.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `noa/configs/ZAKLAD_BTC.json` ca2fbe697301fb918b36381f1ecfaa1c28fd9cc2; `noa/config.py` blob 4039aa7e732b4adca407cf524e2621a7d6cceb0c; `noa/engine.py` blob abdea94b09c5b1666a4e2e9a6056ceed59841b6c
(posledný commit config/engine ba5b5c371). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_BTC):
1. `timeframe` {3m, **5m**} (`checkEvery` musí byť násobkom TF);
2. `lookbackDays` 7–21, krok 7 (**14**);
3. `volMult` 0,8–1,4, krok 0,1 (**1,0**);
4. `checkEvery` {15, 30, 60};
5. `hardStopPct` 0,5–1,25 pct, krok 0,25 (**1,0**; jediný pevný stop, 1 % ≈ 80–168 b MNQ na L; horný kraj 1,25, aby 1 kontrakt pri `fixedQty` = false neprekročil 500 $).
Cieľ (TP) predloha nemá — výstup len na kontrolách pod/nad hranicou pásma; RR nie je pole, pravidlo RR 0,5–2,0 sa tu nedá uplatniť a **pre túto hypotézu neplatí** (rozhodnutie 6. 12. 2026, 104_A bod 4); koniec seansy 16:00 ako jediný výstup okrem pásma je prijatý (Concretum je intradenná z definície). `maxTradesPerDay` 10 a `lastEntryMin` 360 pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
btc-noa --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
BTC (Binance `btcusdt_binance`).

## Obdobie L
BTC L 2019-09-08 – 2022-09-30 (§1; `--timerange 20190908-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2019 (4 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky/rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B BTC 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ETH (`RELATED`), cenové polia prepočíta automat pomerom ZAKLAD_<trh>; PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`gapAdjust` = true, `lastEntryMin` = 360, `maxTradesPerDay` = 10, `tradeDirection` = Both, `weekdaysOnly` = true, `fixedQty` = false (odchýlka, veľkosť z rizika; riziko 1000 $ dáva test §17 (fill v2) automaticky), `legacyPineSizing` = false, `leverage` = 1. Koniec seansy 16:00 NY je v kóde bez prepínača (`noa/engine.py` r. 126, C# `NoaEngine.cs` r. 228) — hlavička ho **výslovne povoľuje** ako logiku hypotézy (§0, 3a.6), lebo predloha iný výstup okrem kontroly pásma nemá.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `fixedQty` = false — rovnako ako `mnq-noa-p16`: rozhodnutie používateľa 6
- `trailVwap` = false — rovnako ako `mnq-noa-p16`: predvoľby testov „bez trailingu“ (§0, 3a.6)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B BTC (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
