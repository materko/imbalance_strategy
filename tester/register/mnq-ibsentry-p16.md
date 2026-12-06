# Hypotéza `mnq-ibsentry-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-ibsentry`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*IBS Entry Zone (IBS model v SD a FVG zónach) (Python predloha `ibsentry`) na MNQ. Krok 3a (nová hypotéza s ladením) podľa **§15.1** (súhlas používateľa 6. 12. 2026). Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/102_B_hlavicky_legacy1.md`),
kontrola C, schvaľuje používateľ. Rodina je legacy (profil vo webapp k 26. 11. 2026, `tester/register/legacy-ibsentry.md`, krok 10); legacy profily ostávajú **len krokom 10**
a ich výsledok je informácia, nikdy stred ani kandidát (3a.4). Toto je iná hypotéza s vlastným registrom, od ZAKLADu.*

## Dôvod edge
V zóne z nerovnováhy vyššieho TF (SD zóna aj FVG) trh predtým prudko odišiel; návrat do nej a nová imbalance v smere zóny značí, že objednávky v zóne ešte platia. Vstup na prieraze imbalance so stopom za swing.

## Zdroj
IBS Pine predloha (`ibs/docs/sources/imbalance_strategy_FULL.pine`) + zóny, port commit `1f16b7330` (25. 9. 2026).

## Domovský trh (krok 3a.6)
**MNQ — dôkaz áno (config + git):** IBS polia dedí z `ibs` (`ibs/config.py` r. 596–599 „ladené na MNQ“), `1f16b7330` pridal `ibsentry/configs/multicharts_mnq_3m.json` (golden BTC profily sú len parita s TradingView). Body ostávajú; v 8c ich automat prepočíta.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **110 548** (`legacy-ibsentry.jsonl`, kľúče ibsentry, ibsentrynet, ibsentryneteod, ibsentryes…, ibsentryeur, ibsentrymgc, ibsentrymym…) + 18 (`legacy-ibsfvg.jsonl`) = **110 566** + pokusy `mnq-ibsfvg` (beží na engine `ibsentry`, 92_B N8). **Výhrada:** `mnq-ibsfvg` je ten istý engine len s FVG/IFVG zónami bez SD zón — C rozhodne, či `mnq-ibsentry` nie je duplicita (vtedy nezadávať). Kľúč `ibsentry` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-ibsentry`, `legacy-ibsfvg`
- Príbuzné hypotézy (§15): `mnq-ibsfvg`, `mnq-ibsentry`
- Príbuzná `mnq-ibsfvg` (ten istý engine `ibsentry` bez SD zón, ❌ walk-forward 5. 12. 2026, commit 8b23a9bc3): N = `ibsentry` 110 548 + `ibsfvg` 18 + všetky pokusy `mnq-ibsfvg`.

## Východisko (krok 3a.1)
`tradebot/strategies/ibsentry/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 3m), commit c5cd4fca2,
git blob `ibsentry/configs/ZAKLAD_MNQ.json` 848d4dffef4aa91a5a738bba7811eecbcc0413fd; `ibsentry/config.py` blob 33eea5a5e8f2fee9f856dea7e0a5c6a88927a335; `ibsentry/engine.py` blob 7e18c2453b8f08cdb6efbbe91c66cd220a358ff8
(posledný commit config/engine a79a16fdd). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {**3m**, 5m};
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
3. `slLookback` 5–20, krok 5 (**10**);
4. `minImbSizePoints` 1,5–4,0 abs, krok 0,5 (**2,5**);
5. `zoneValidHours` 3–12, krok 3 (**6**).
`fvgMinSize` 5 abs a `useStructureFilter` false pevné (tým sa líši od `mnq-ibsfvg`).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-ibsentry --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
Vybrané vopred, neladí sa: vlastný model IBS (`enableImbEntry` = true, `enablePinBarEntry` = false, `enableEngulfingEntry` = false), zóny SD aj FVG (`enableZoneDetection` = true, `enableFvgTrading` = true, `enableIfvgTrading` = false), bez filtra objemu a špičky (`useVolumeFilter` = false, `spikeFilter` = false).

## Pevné parametre
**`enableZoneDetection` = true (SD zóny pevne zapnuté, 104_A bod 3 — jediný rozdiel oproti `mnq-ibsfvg`, ❌ WF 5. 12.; neladí sa ani nevypína)**, `enableFvgTrading` = true (default), `fvgMinSize` = 5, `useStructureFilter` = false, `zoneDetectionTF` = 5, seansy (sess2 NY, sess3 Londýn — burzové hodiny), `slBufferTicks` = 2, `maxDailyWins` = 5, `enableTrailing` = false, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `maxLossDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; pole rizika IBS, ZAKLAD 350; SL zo swingu p90 44 b = 88 $, prežije 100 %; `slLookback` 20 odhad p90 ~70 b
- `closeAtSessionEnd` = false — predvoľby testov „bez konca seansy“ (§0)

Kontrolný beh sizingu 102_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`, strop rizika vypnutý): `20261206-142824-eb5169` (MNQ 6–8/2020: p50 24 b, p90 44 b, max 102 b). Nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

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
