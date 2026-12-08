# Hypotéza `btc-demobreakout`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“). Stratégia zatiaľ nemala v smernici žiadnu hypotézu. Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Demo Donchian Breakout (`demo_breakout`) na BTC. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Zavretie za Donchianovým kanálom (najvyššie / najnižšie `channelLen` sviečok) zachytí začiatok trendu (klasické sledovanie trendu, Donchian / Turtle).

## Zdroj
Ukážková Pine stratégia repozitára `tradebot/strategies/demo_breakout/docs/sources/demo_breakout.pine`, commit `3e7db7a19` (6. 9. 2026). Vonkajší zdroj s výsledkami nie je (Donchian / Turtle je známa myšlienka, nie výsledok na našich dátach).

## Domovský trh (krok 3a.6)
**BTC — predvolený profil `ZAKLAD_BTC`** (spec `default_profile`); polia v ATR a dĺžkach, žiadne v bodoch.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. Ukážková stratégia bez legacy profilov a bez ladenia.
- N rodiny (§15): žiadne
- Príbuzné hypotézy (§15): žiadne

## Východisko (krok 3a.1)
`tradebot/strategies/demo_breakout/configs/ZAKLAD_BTC.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `demo_breakout/configs/ZAKLAD_BTC.json` f98b753912bf19dfa7510fdaa0641c2c2ced5bf8; `demo_breakout/config.py` blob 38b9cc593e430b0b83fbf3db2a3a72e897d5dc2f; `demo_breakout/engine.py` blob 0104a589fa960616ba5a2e2b086151aa267362a4
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
4 voľné parametre (stred = ZAKLAD_BTC, TF 5m pevný):
1. `channelLen` 10–40, krok 10 (**20**);
2. `slAtrMult` 1,0–2,5 atr, krok 0,5 (**1,5**);
3. `rrRatio` 0,5–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5);
4. `exitMode` {**opposite**, tp_only}.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
btc-demobreakout --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
`atrLen` = 14, `allowShort` = true. Riziko na obchod 1000 $ dáva pri teste §17 (fill v2) automaticky; `fixedQty` = false (veľkosť z rizika), `legacyPineSizing` = false, `leverage` = 1.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Zdroj nie je publikovaný pred naším prvým pohľadom na dáta (§2, A15).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B BTC (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
