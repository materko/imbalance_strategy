# Hypotéza `mnq-ibszones`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-ibs-p16` pre stratégiu `ibszones` (IBS so synchronizovanou detekciou zón, `ibszones/config.py`: parametre a rozsahy zámerne zhodné s `ibs`). Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-ibs-p16`, stredy mriežky = ZAKLAD_MNQ. Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*IBS plus zmena zón (`ibszones`) na MNQ. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
V zóne z veľkej nerovnováhy (imbalance) na vyššom TF trh predtým prudko odišiel; návrat do nej a nová imbalance v smere
zóny značí, že objednávky v zóne ešte platia. Vstup na prieraze imbalance s krátkym stopom za swing.

Hypotéza overuje tú istú myšlienku s inou (synchronizovanou) detekciou zón (`ibszones/htf.py`); samostatná hypotéza, kópia `mnq-ibs-p16`.

## Zdroj
Pine `tradebot/strategies/ibs/docs/sources/imbalance_strategy_FULL.pine` (zdroj pravdy defaultov, golden testy proti
TradingView), port commit `85409a38d` (6. 9. 2026). Vonkajší publikovaný zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
MNQ — domovský trh `ibs` (podľa `mnq-ibs-p16`); `ibszones` má tie isté parametre a ZAKLAD_MNQ bez prepočtu.
## Štúdie a výskumy
Prevzaté z `mnq-ibs-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = 10 514 (`legacy-ibs.jsonl`, kľúče ibs, ibsnet) + 21 (`legacy-ibszones.jsonl` —
`ibszones` je tá istá myšlienka s inou detekciou zón, §0, samostatná hypotéza nebude) = **10 535**. Kľúč `ibs` je v `k0` trezoru B MNQ (rodina trezor videla).
Výsledok legacy-ibs (krok 10 ❌) je informácia, nikdy stred ani kandidát (3a.4).
- N rodiny (§15): `legacy-ibs`, `legacy-ibszones`
- Príbuzné hypotézy (§15): `mnq-ibs`, `mnq-ibs-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/ibszones/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 3m), commit c5cd4fca2,
git blob `ibszones/configs/ZAKLAD_MNQ.json` ce79f7571a7947bcedf32f30d9eed4d6e9b482cb; `ibszones/config.py` blob 0154ffe0a179ab617ddf0600cc670093b7d98201
(posledný commit config/engine 1f16b7330). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {**3m**, 5m};
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.);
3. `slLookback` 5–20, krok 5 (**10**);
4. `minImbSizePoints` 1,5–4,0 abs, krok 0,5 (**2,5**);
5. `useStructureFilter` {false, true} (`structureSwingLen` = 5 pevné).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-ibszones --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
Vybrané vopred, neladí sa: vstup z **imbalance** podľa Pine (`enableImbEntry` = true, typ príkazu z defaultu),
**pin bar a engulfing vypnuté** (`enablePinBarEntry` = false, `enableEngulfingEntry` = false); `spikeFilter` = false.

## Pevné parametre
Všetky ostatné polia z Pine defaultu (seansy `sess1…3*`, zdroje zón, `structureSwingLen` = 5, `minSlDistance` = 0,
`legacyPineSizing` = false, `leverage` = 1,
`enableTrailing` = false).
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `maxLossDollar` = 500 — rovnako ako `mnq-ibs-p16`: rozhodnutie používateľa 5
- `closeAtSessionEnd` = false — rovnako ako `mnq-ibs-p16`: predvoľby testov „bez konca seansy“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Najviac 🟡: trezor B MNQ je vyčerpaný (k≈160) a dáta NQ 2010+ nemáme (rozhodnutie používateľa 5. 12. 2026); ✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
