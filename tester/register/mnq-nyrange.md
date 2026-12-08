# Hypotéza `mnq-nyrange`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“). Stratégia zatiaľ nemala v smernici žiadnu hypotézu. Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NY RANGE 1.0 (kanál) (`nyrange`) na MNQ. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Kanál z pivotov po otvorení New Yorku zachytí ranné vyrovnávanie; prvé zavretie mimo kanála s objemom nad predošlou sviečkou značí koniec vyrovnávania a smer dňa.

## Zdroj
Zadanie používateľa 16. 11. 2026 (Pine skript „NY Channel Breakout“), port commit `1e2f1f2d4` (7. 12. 2026), `nyrange/config.py` r. 1–25. Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu:** `1e2f1f2d4` pridal len profily MNQ (`ZAKLAD_MNQ`, `NYRANGE_RR2_WR`). Rezervy `slBuf`, `maBuf` v bodoch sú 0 (vypnuté).

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. Myšlienka prierazu ranného rozsahu NY: `range`, `orb`.
- N rodiny (§15): `legacy-orb15`
- Príbuzné hypotézy (§15): `mnq-range`, `mnq-orb`

## Východisko (krok 3a.1)
`tradebot/strategies/nyrange/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 1m), commit 1e2f1f2d4,
git blob `nyrange/configs/ZAKLAD_MNQ.json` 8d49c27313709d97420deed44d8dcfe5dd5abce8; `nyrange/config.py` blob 002fcbdec82db3fe705fe2352b65ade06228a18d; `nyrange/engine.py` blob 21f8b1260a7de1897790874752bb61ae691f2904
(posledný commit config/engine 1e2f1f2d4). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ, TF 1m pevný ako ZAKLAD — pivoty a okno sú v baroch grafu):
1. `pivLen` 2–5, krok 1 (**3**);
2. `maxAge` {30, **60**, 120};
3. `maxTrades` 1–3, krok 1 (**3**);
4. `slLook` 1–4, krok 1 (**1**);
5. `rr` 0,5–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-nyrange --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky/rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí baru prierazu (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false). Filter objemu `volMode` = predošlá sviečka je logika zdroja.

## Pevné parametre
`openH`:`openM` = 9:30, `endH`:`endM` = 12:00, `closeEnd` = true (koniec okna je logika zdroja — hlavička ho **výslovne povoľuje**, §0, 3a.6), `dirMode` = oba smery, `allowLong` = true, `allowShort` = true, `volMode` = predošlá sviečka, `volN` = 5, `volMult` = 1, `slBuf` = 0, `useTP` = true, `useMA` = false. Riziko na obchod 1000 $ dáva pri teste §17 (fill v2) automaticky; `fixedQty` = false (veľkosť z rizika), `legacyPineSizing` = false, `leverage` = 1.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Zdroj nie je publikovaný pred naším prvým pohľadom na dáta (§2, A15).

## Označenie výsledkov
Najviac 🟡: trezor B MNQ je vyčerpaný (k≈160) a dáta NQ 2010+ nemáme; ✅ len cez trezor C. 1m graf: obchodov môže byť veľa, náklad rozhodne break-even.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
