# Hypotéza `es-ibsentry`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-ibsentry-p16` pre trh ES. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-ibsentry-p16`, stredy mriežky = ZAKLAD_ES (cenové polia prepočítané pomerom ZAKLAD_ES / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*IBS Entry Zone (IBS model v SD a FVG zónach) (Python predloha `ibsentry`) na ES. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
V zóne z nerovnováhy vyššieho TF (SD zóna aj FVG) trh predtým prudko odišiel; návrat do nej a nová imbalance v smere zóny značí, že objednávky v zóne ešte platia. Vstup na prieraze imbalance so stopom za swing.

Na ES sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-ibsentry-p16`).

## Zdroj
IBS Pine predloha (`ibs/docs/sources/imbalance_strategy_FULL.pine`) + zóny, port commit `1f16b7330` (25. 9. 2026).

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-ibsentry-p16`: **MNQ — dôkaz áno (config + git):** IBS polia dedí z `ibs` (`ibs/config.py` r. 596–599 „ladené na MNQ“), `1f16b7330` pridal `ibsentry/configs/multicharts_mnq_3m.json` (golden BTC profily sú len parita s TradingView). Body ostávajú; v 8c ich automat prepočíta.

**ES nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_ES` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_ES.

## Štúdie a výskumy
Prevzaté z `mnq-ibsentry-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **110 548** (`legacy-ibsentry.jsonl`, kľúče ibsentry, ibsentrynet, ibsentryneteod, ibsentryes…, ibsentryeur, ibsentrymgc, ibsentrymym…) + 18 (`legacy-ibsfvg.jsonl`) = **110 566** + pokusy `mnq-ibsfvg` (beží na engine `ibsentry`, 92_B N8). **Výhrada:** `mnq-ibsfvg` je ten istý engine len s FVG/IFVG zónami bez SD zón — C rozhodne, či `mnq-ibsentry` nie je duplicita (vtedy nezadávať). Kľúč `ibsentry` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-ibsentry`, `legacy-ibsfvg`
- Príbuzné hypotézy (§15): `mnq-ibsentry`, `mnq-ibsentry-p16`, `mnq-ibsfvg`

## Východisko (krok 3a.1)
`tradebot/strategies/ibsentry/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 3m), commit c5cd4fca2,
git blob `ibsentry/configs/ZAKLAD_ES.json` d90d55e0a117300d5a15282917aceedf515313ef; `ibsentry/config.py` blob 33eea5a5e8f2fee9f856dea7e0a5c6a88927a335; `ibsentry/engine.py` blob 7e18c2453b8f08cdb6efbbe91c66cd220a358ff8
(posledný commit config/engine a79a16fdd). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
4 voľné parametre (stred = ZAKLAD_ES):
1. `timeframe` {**3m**, 5m};
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
3. `slLookback` 5–20, krok 5 (**10**);
4. `zoneValidHours` 3–12, krok 3 (**6**).
`fvgMinSize` 1,25 abs (ZAKLAD_ES) a `useStructureFilter` false pevné (tým sa líši od `mnq-ibsfvg`). `minImbSizePoints` = ZAKLAD_ES (2 ticky = 0,5 b) **pevné**: v bodoch je pod rozsahom Pine (min 1 b) a automat ladí veľkostné pole len v jednotke poľa (abs), nie v tickoch.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-ibsentry --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
Vybrané vopred, neladí sa: vlastný model IBS (`enableImbEntry` = true, `enablePinBarEntry` = false, `enableEngulfingEntry` = false), zóny SD aj FVG (`enableZoneDetection` = true, `enableFvgTrading` = true, `enableIfvgTrading` = false), bez filtra objemu a špičky (`useVolumeFilter` = false, `spikeFilter` = false).

## Pevné parametre
**`enableZoneDetection` = true (SD zóny pevne zapnuté, 104_A bod 3 — jediný rozdiel oproti `mnq-ibsfvg`, ❌ WF 5. 12.; neladí sa ani nevypína)**, `enableFvgTrading` = true (default), `fvgMinSize` = 1,25 (ZAKLAD_ES), `useStructureFilter` = false, `zoneDetectionTF` = 5, seansy (sess2 NY, sess3 Londýn — burzové hodiny), `slBufferTicks` = 1 (ZAKLAD_ES), `maxDailyWins` = 5, `enableTrailing` = false, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `maxLossDollar` = 500 — rovnako ako `mnq-ibsentry-p16`: rozhodnutie používateľa 5
- `closeAtSessionEnd` = false — rovnako ako `mnq-ibsentry-p16`: predvoľby testov „bez konca seansy“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B ES (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
