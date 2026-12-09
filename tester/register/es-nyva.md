# Hypotéza `es-nyva`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“). Stratégia zatiaľ nemala v smernici žiadnu hypotézu. Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NY VA BREAKOUT 1.0 na ES (`nyvaes`) na ES. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Value area prvej newyorskej hodiny ukazuje cenu, ktorú trh ráno prijal; zavretie mimo nej po konci rangeu značí odmietnutie tejto ceny a pohyb k novej rovnováhe (aukčná teória trhu).

## Zdroj
Pine skript používateľa NY VA BREAKOUT 1.0 (iCloud VOLUME-PROFILE, nie v repozitári), port `nyva/config.py`; ES kópia commit `4fe39a7b6` (23. 10. 2026). Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**MNQ (NQ)** pre `nyva`; `nyvaes` je kópia pre ES (`4fe39a7b6`, „aby sa dala testovať podľa smernice zvlášť od MNQ“). Cenové polia ZAKLAD_ES: `slBufferTicks` 4 → 1 tick (pomer ATR).

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. Rodina `nyva` má legacy profily (`legacy-nyva`, krok 10).
- N rodiny (§15): `legacy-nyva`
- Príbuzné hypotézy (§15): žiadne

## Východisko (krok 3a.1)
`tradebot/strategies/nyvaes/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 3m), commit c5cd4fca2,
git blob `nyvaes/configs/ZAKLAD_ES.json` 98fd58187f689475e0fb380761987c75ed6860de; `nyvaes/config.py` blob f0abb308137e907d8b4058d5e2265bc64a990a4b
(posledný commit config/engine 4fe39a7b6). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {**3m**, 5m};
2. `valueAreaPct` 60–80, krok 5 (**70**);
3. `confirmCloses` 1–3, krok 1 (**1**);
4. `slBufferTicks` 1–4, krok 1 (**1**; ZAKLAD_ES);
5. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-nyva --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 roky/rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B ES 2010-06-06 – 2014-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market, `entryMode` = close), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`rangeStartH`:`M` = 9:30, `rangeEndH`:`M` = 10:30, `entryEndH`:`M` = 16:00, `profileRows` = 60, `allowLong` = true, `allowShort` = true, `maxTradesPerDay` = 1, `useVwap` = false, `vaMinPoints` = 0, `vaMaxPoints` = 0, `useShape` = false, `maxSlPoints` = 0, `maxSlAtr` = 0, `useCloseTime` = false. Riziko na obchod 1000 $ dáva pri teste §17 (fill v2) automaticky; `fixedQty` = false (veľkosť z rizika), `legacyPineSizing` = false, `leverage` = 1.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Zdroj nie je publikovaný pred naším prvým pohľadom na dáta (§2, A15).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B ES (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
