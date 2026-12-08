# Hypotéza `btc-onbiasorb`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-onbiasorb-p16` pre trh BTC. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-onbiasorb-p16`, stredy mriežky = ZAKLAD_BTC (cenové polia prepočítané pomerom ZAKLAD_BTC / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Overnight Bias ORB (Pine predloha, IQ Capital) (Python predloha `onbiasorb`) na BTC. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Smer noci (overnight bias) určuje, ktorou stranou sa oplatí obchodovať prieraz otváracieho rozsahu RTH; ADX filtruje bezsmerné dni.

Na BTC sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-onbiasorb-p16`).

## Zdroj
Pine `tradebot/strategies/onbiasorb/docs/sources/overnight_bias_orb.pine` (video „Hedge Fund Manager TOP 3 Strategies“, IQ Capital), commit `2ec9ea07c` (9. 10. 2026).

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-onbiasorb-p16`: **MNQ — dôkaz áno (Pine + git):** `overnight_bias_orb.pine` r. 3 a 18 „NQ / MNQ, 15 min“, `2ec9ea07c` pridal profil `onbiasorb/configs/mnq_databento_15m.json`. Prahy v % ATR → nič sa neprepočítava.

**BTC nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_BTC` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_BTC.

## Štúdie a výskumy
Prevzaté z `mnq-onbiasorb-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. **Myšlienka ORB (81_C, ako `mnq-orb`):** N = 331 880 (`orb`, `breakout`, `orb15`, `flashorb`, `vwaporb`, `onbiasorb`, `orbgap`, `legacy-*.jsonl`) + pokusy `mnq-orb` a `es-breakout` + pokusy ostatných ORB hypotéz návrhu 102_B (`mnq-orb15`, `mnq-flashorb`, `mnq-vwaporb`, `mnq-onbiasorb`); vlastná rodina `onbiasorb` = 29 159 je v tom už zarátaná. Kľúč `onbiasorb` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-orb`, `legacy-breakout`, `legacy-orb15`, `legacy-flashorb`, `legacy-vwaporb`, `legacy-onbiasorb`, `legacy-orbgap`, `legacy-ivb`
- Príbuzné hypotézy (§15): `es-breakout`, `mgc-mtkorb`, `mnq-breakout`, `mnq-flashorb`, `mnq-ivb`, `mnq-onbiasorb`, `mnq-onbiasorb-p16`, `mnq-orb`, `mnq-orb15`, `mnq-vwaporb`

## Východisko (krok 3a.1)
`tradebot/strategies/onbiasorb/configs/ZAKLAD_BTC.json` (predvolené hodnoty kódu, `_timeframe` 15m), commit c5cd4fca2,
git blob `onbiasorb/configs/ZAKLAD_BTC.json` 557867d8985e3135ad36956bb01888673979ec5b; `onbiasorb/config.py` blob d5dd2581c97e29c9b709fbee7b850ff06a8df598; `onbiasorb/engine.py` blob 38f558bac2594b5b09dc78d8d0d241cb2e5f31d6
(posledný commit config/engine 9e5c3b86c). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_BTC):
1. `timeframe` {5m, **15m**};
2. `slPct` 20–40, krok 5 (**30**; % priemerného ATR);
3. `rr` 0,5–2,0, krok 0,25 (odchýlka **2,0**, ZAKLAD 3,0; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
4. `adxMin` 15–30, krok 5 (**20**);
5. `minEntryHHMM` {900, 930, 1000}.


Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
btc-onbiasorb --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
`onStartHHMM` = 0, `rthHHMM` = 830, `exitHHMM` = 1430 (pri vypnutom časovom výstupe len koniec vstupov), `atrLen` = 14, `avgLen` = 15, `adxLen` = 14, `atrSource` (seansa 0:00–16:00 CT), `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `rr` = 2.0 — rovnako ako `mnq-onbiasorb-p16`: RR 0,5–2,0 (predvoľby používateľa)
- `useTimeExit` = false — rovnako ako `mnq-onbiasorb-p16`: predvoľby testov „bez konca seansy“ (§0, 3a.6)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B BTC (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
