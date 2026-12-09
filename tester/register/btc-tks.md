# Hypotéza `btc-tks`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-tks-p16` pre trh BTC. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-tks-p16`, stredy mriežky = ZAKLAD_BTC (cenové polia prepočítané pomerom ZAKLAD_BTC / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*TKS 1.0 (NQ Kompas) (Python predloha `tks`) na BTC. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
NQ Kompas meria trend dňa na Nasdaqu; keď zotrvá za hranicou niekoľko zavretí po sebe, deň má smer a vstup v jeho smere so stopom za swing nesie pokračovanie.

Na BTC sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-tks-p16`).

## Zdroj
Zadanie používateľa (TKS 1.0), port commit `bbb8ce02c` (18. 10. 2026), `tks/config.py` r. 1–5.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-tks-p16`: **MNQ — dôkaz áno (config + git):** `tks/config.py` r. 1–5 „NQ Kompas … Konštanty sú pevné (MNQ 2019-06 – 2025-09)“, `bbb8ce02c` pridal len profily `tks/configs/mnq_databento_3m*.json`. Body ostávajú ako v kóde.

**BTC nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_BTC` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_BTC.

## Štúdie a výskumy
Prevzaté z `mnq-tks-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **96 144** (`legacy-tks.jsonl`, kľúče tks, tksnet, tksneteod, tksbtc…, tkses…, tkseur…, tksmgc…, tksmym…). Kľúč `tks` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-tks`
- Príbuzné hypotézy (§15): `mnq-tks`, `mnq-tks-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/tks/configs/ZAKLAD_BTC.json` (predvolené hodnoty kódu, `_timeframe` 3m), commit c5cd4fca2,
git blob `tks/configs/ZAKLAD_BTC.json` 24b3294e391e26c65b75fde9b9c968e0c0360c4f; `tks/config.py` blob 3ca11934f04d1512271979cc7c86d707422da6a4; `tks/engine.py` blob 8500ff88c745bb2b45b37d3cb6634c19aa19f90b
(posledný commit config/engine 8d217c9e2). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_BTC):
1. `timeframe` {**3m**, 5m};
2. `loLevel` 25–45, krok 5 (**35**);
3. `hiLevel` 55–75, krok 5 (**65**);
4. `nConf` 1–5, krok 1 (**3**);
5. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
`slMode` = swing, `pivLen` = 3 pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
btc-tks --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
`slMode` = swing, `pivLen` = 3, `sessOpenMin`/`sessCloseMin` (burzové hodiny), `entryStartMin` = 0, `entryEndMin` = 390, `maxSlPoints` = 0, `maxTradesPerSession` = 0, `closeAtSessionEnd` = false (default), `tradeDirection` = Both, `fixedQty` = false (odchýlka, veľkosť z rizika; riziko 1000 $ dáva test §17 (fill v2) automaticky), `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `fixedQty` = false — rovnako ako `mnq-tks-p16`: rozhodnutie používateľa 6

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B BTC (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
