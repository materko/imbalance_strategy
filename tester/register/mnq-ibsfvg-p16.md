# Hypotéza `mnq-ibsfvg-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-ibsfvg`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*IBS FVG (IBS Entry Zone len so zónami FVG a IFVG) na MNQ. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Rodina `ibsfvg` k 26. 11. 2026 vo webapp profil nemala (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam); legacy-ibsfvg (krok 10, ❌) testoval päť profilov LEN_* z neskoršieho výberu → nová hypotéza od ZAKLADu (rozhodnutie používateľa 5. 12. 2026 (1)). Výhrada pre C: logika je `ibsentry` (legacy, profily vo webapp) s vypnutými zdrojmi S/R a likvidity.*

## Dôvod edge
Nevyplnená medzera (FVG) je miesto, kde trh prešiel bez obchodu; návrat do nej a imbalance v smere medzery dáva vstup
s krátkym stopom. Inverzné FVG (prerazené zatvorením) menia stranu a slúžia ako zóna opačného smeru.

## Zdroj
Zadanie používateľa, commit `a79a16fdd` (26. 9. 2026) „IBS FVG + IFVG len nad zónami z imbalance“; IBS polia z Pine
`ibs/docs/sources/imbalance_strategy_FULL.pine`. Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**MNQ — dôkaz áno (git):** commit `a79a16fdd` pridal profil `multicharts_mnq_3m` (spolu s golden BTC profilmi parity);
bodové polia dedí z `ibs` („ladené na MNQ“, `ibs/config.py` r. 596–599), `fvgMinSize` = 5 abs z `ibsentry` (commit `1f16b7330`).

## Štúdie a výskumy
- N rodiny (§15): `legacy-ibsentry`, `legacy-ibsfvg`
- Príbuzné hypotézy (§15): `mnq-ibsfvg`
Hypotéza nevychádza zo štúdie. **N = 110 566 pevne** (96_A N8) = 18 (`legacy-ibsfvg.jsonl`) + 110 548 (`legacy-ibsentry.jsonl`)
+ pokusy krokov 10 v tých súboroch: kód `ibsfvg` je engine `ibsentry` s príznakom FVG (commit `a79a16fdd` mení
`ibsentry/engine.py`), teda tá istá myšlienka (vstup IBS v zóne + FVG) — rodina sa ráta celá, nie len 18. Kľúč `ibsfvg` je v `k0` trezoru B MNQ (rodina trezor videla).

## Východisko (krok 3a.1)
`tradebot/strategies/ibsfvg/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `ibsfvg/configs/ZAKLAD_MNQ.json` f8227bf2bb185b648878ddc654c7583968e59dc2; `ibsfvg/config.py` blob 815afc958e7d410026f8b8e5c4d424f25c3102de; `ibsentry/engine.py (engine predlohy)` blob 7e18c2453b8f08cdb6efbbe91c66cd220a358ff8
(posledný commit config/engine a79a16fdd). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {**3m**, 5m};
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.);
3. `fvgMinSize` 2,5–10 abs, krok 2,5 (**5**);
4. `slLookback` 5–20, krok 5 (**10**);
5. `minImbSizePoints` 1,5–4,0 abs, krok 0,5 (**2,5**).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-ibsfvg --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky/rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 110 566 + všetky pokusy tejto hypotézy), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k0 = 164 (k_eff MNQ zatiaľ necommitnuté → platí k); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup z **imbalance** (`enableImbEntry` = true), **pin bar a engulfing vypnuté**;
`spikeFilter` = false.

## Pevné parametre
`enableFvgTrading` = true, `enableIfvgTrading` = true, `fvgUse5m/15m/30m/60m` = true, ostatné z defaultu (`enableTrailing` = false,
`leverage` = 1).
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `maxLossDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 350; SL p90 44 b = 88 $ ≤ 500 $, prežije 100 %
- `closeAtSessionEnd` = false — predvoľby testov „bez konca seansy“ (§0)

Kontrolný beh sizingu 92_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`): `20261205-203850-df7e14` (MNQ 6–8/2020). Beh ukázal aj PF na L (96_A N7) — nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč
rodiny je v `k0` trezoru B MNQ (`vaults.json`, rodina trezor už videla, §1 „Dnešné stratégie“) → aj preto najviac 🟡,
✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
