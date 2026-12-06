# Hypotéza `mgc-spravy-r2`

*Náhrada `mgc-spravy` (6. 12. 2026): automat v kroku 4 nerešpektoval výnimku pod limit obchodov (dno ladenia 60/rok vyradilo všetky epochy, „bez víťaza“), opravené v kóde. Hlavička je inak zhodná; pokusy `mgc-spravy` (174) sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*SPRÁVY 3.0 (zlato po červených správach USA, pravidlo pre každú správu) na MGC. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Každá červená správa USA (FOMC, CPI, PPI, PCE, JOLTS) hýbe zlatom svojím spôsobom (fade / trend) — pravidlo na správu.

## Zdroj
Výskum 29. 10. 2026 (MGC 2021–2026, iCloud SPRAVY/vyskum/VYSKUM_SPRAVANIE_MGC_2026-10-29.md), port commit `0e9d8191a`.

## Domovský trh (krok 3a.6)
**MGC — dôkaz z gitu a configu:** commit `0e9d8191a` pridal profily `spravy/configs/mgc_databento_5m*.json`; config „zlato po červených správach USA“.

## Štúdie a výskumy
**Zo štúdie** (výskum MGC 2021–2026 — videl L, trezor B aj rok A) → **§15 (rozhodnutie používateľa 6. 12. 2026: všetky stratégie sa ladia):** rodina ide ako hypotéza s ladením od ZAKLAD_MGC. N rodiny = **126** (`legacy-spravy.jsonl`, kľúče spravy, spravyeur, spravyeurnet, spravynet) + výskum (12 typov správ). **Trezor B MGC otvorili SPRÁVY** (`spravynet` peek, POKRACOVANIE) → najviac 🟡.
- N rodiny (§15): `legacy-spravy`
- Príbuzné hypotézy (§15): `mgc-spravy`

## Východisko (krok 3a.1)
`tradebot/strategies/spravy/configs/ZAKLAD_MGC.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `spravy/configs/ZAKLAD_MGC.json` 69855d488ea77f5ddbf35994e74c269c5ad7896f; `spravy/config.py` blob 4dd00d7bb281a52c06b0cc502b41bc8e8468f1fb; `spravy/engine.py` blob 8d88043a975ce967ea7e3a32fec0ce97234fa2fb
(posledný commit config/engine 563c9ead2). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MGC + odchýlky):
1. `timeframe` {3m, **5m**};
2. `slBuffer` 0,5–1,5 atr, krok 0,25 (**1,0**);
3. `minLeg` 0,0–1,0 atr, krok 0,25 (**0,0**);
4. `r1Hold` 115–235, krok 30 (**175**; FOMC fade);
5. `r3Hold` 30–120, krok 30 (**60**; CPI fade).
Pravidlá r1…r8 (udalosti, režimy, okná) sú pevné podľa výskumu; výstup časom (`rNHold`) je myšlienka, nie koniec seansy.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mgc-spravy --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MGC (Databento `mgc_databento`).

## Obdobie L
MGC L 2023-01-01 – 2025-09-03 (§1; `--timerange 20230101-20250904`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2020-01-01 – 2022-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku**, pri výnimke (nižšie) **≥ 20 za rok**
  (neúplný rok pomerne × mesiace / 12; 2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (3 roky L → 2);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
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
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
Výber správ (`useFOMC`, `useCPI`, `usePPI`, `useJOLTS`, `usePCE` = true, ostatné false), pravidlá `r1…r8` okrem `r1Hold`, `r3Hold`, `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `r4RR` = 2.0 — RR 0,5–2,0 (predvoľby používateľa): ZAKLAD 3,0 pre PPI fade

Sizing: ZAKLAD má `riskDollar` = 500. **Známe obmedzenie:** SL p50 117 $, p90 2 308 $ — pravidlá so `rNStop` (FOMC, CPI, JOLTS) dávajú stop stovky bodov; pri 500 $ prežije ~67 % (18/27), ~33 % signálov sizing zahodí. Zadať / nezadať rozhoduje používateľ.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-142740-da72ad` (MGC 1–6/2024, 27 obchodov). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Pod 50 obchodov za rok L (§16; správy USA, kontrolný beh ~54/rok pred stropom sizingu, po ňom ~36/rok). Výnimka §13.5: +0,5 na t_req, ≥ 150 obchodov v trezore B (3 roky → pri ~36/rok **nedosiahnuteľné** bez väčšieho rizika). Schvaľuje používateľ.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým pohľadom na dáta (A15).

## Označenie výsledkov
Najviac 🟡: trezor B MGC otvorili SPRÁVY (POKRACOVANIE) a štúdia videla trezor aj rok A; ✅ len cez trezor C. 8c preskočené (SI chýba).

**Očakávané ⏳ (104_A bod 7, H2):** pri ZAKLADe ~54 obchodov/rok, po sizingu 500 $ ~36/rok — **~33 % signálov sa zahodí** (stop `rNStop` FOMC/CPI/JOLTS stovky bodov, p90 2 308 $ na 1 kontrakt; kontrolný beh `20261206-142740-da72ad`), ako `es-structure-r2`; ≥ 150 obchodov v trezore je nedosiahnuteľné. Výsledok sa ukáže s touto poznámkou.

## Iný režim
- režim MGC: iný (štvrťroky mimo IQR L 1.1213–1.2651 %: 2020Q2, 2020Q3, 2020Q4, 2021Q1, 2021Q3, 2021Q4, 2022Q1, 2022Q2, 2022Q4; pokles B 21.6 % / L 10.9 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
