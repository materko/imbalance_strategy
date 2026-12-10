# Hypotéza `mgc-ibsentrymgc-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `mnq-ibsentry-p16`, cenové polia prepočítané pre MGC pomerom ZAKLAD (krok 3a.5); `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*IBS EZ MGC (kľúč `ibsentrymgc`) na MGC. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
V zóne z nerovnováhy vyššieho TF (SD zóna aj FVG) trh predtým prudko odišiel; návrat do nej a nová imbalance v smere zóny značí, že objednávky v zóne ešte platia. Vstup na prieraze imbalance so stopom za swing.

## Zdroj
IBS Pine predloha (`ibs/docs/sources/imbalance_strategy_FULL.pine`) + zóny, port commit `1f16b7330` (25. 9. 2026).

## Domovský trh (krok 3a.6)
Kľúč `ibsentrymgc` je kópia predlohy `ibsentry` pre jeden trh **MGC** (krok 3a.8) — trh hlavičky = trh kópie; ceny v bodoch sú v ZAKLAD_MGC kópie. Domovský trh predlohy podľa `mnq-ibsentry-p16`: **MNQ — dôkaz áno (config + git):** IBS polia dedí z `ibs` (`ibs/config.py` r. 596–599 „ladené na MNQ“), `1f16b7330` pridal `ibsentry/configs/multicharts_mnq_3m.json` (golden BTC profily sú len parita s TradingView). Body ostávajú; v 8c ich automat prepočíta.

## Štúdie a výskumy
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`mgc-ibsentrymgc-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Hypotéza nevychádza zo štúdie; štúdia trhu MGC v §1 nie je uvedená v zdrojovej hlavičke.

## Východisko (krok 3a.1)
`tradebot/strategies/ibsentrymgc/configs/ZAKLAD_MGC.json` (predvolené hodnoty kódu kľúča `ibsentrymgc`), git blob `ibsentrymgc/configs/ZAKLAD_MGC.json` dddc7ae6bbb7e6c2d1d17df4bfa80fb542660f22; `ibsentrymgc/config.py` blob d66cf9f7c5dd90f63df38e03aaf72784ab437c61.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MGC):
1. `timeframe` {**3m**, 5m};
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
3. `slLookback` 5–20, krok 5 (**10**);
4. `minImbSizePoints` 0,1–0,6 abs, krok 0,1 (**0,3**; ×0.12 = ZAKLAD kópie / ZAKLAD predlohy, krok 3a.5; v predlohe: 1,5–4,0 abs, krok 0,5 (**2,5**);)
5. `zoneValidHours` 3–12, krok 3 (**6**).
`fvgMinSize` 5 abs a `useStructureFilter` false pevné (tým sa líši od `mnq-ibsfvg`).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis mgc-ibsentrymgc-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MGC (Databento `mgc_databento`).

## Obdobie L
MGC L 2023-01-01 – 2025-09-03 (§1; `--timerange 20230101-20250904`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2020-01-01 – 2022-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status mgc-ibsentrymgc-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (3 rokov L → 2);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = len pokusy tejto
  hypotézy — bez rodín, rozhodnutie používateľa 10. 12. 2026), PBO, haircut, break-even (≥ 2× náklad §3), test proti
  náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MGC 2020-01-01 – 2022-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): MGC nemá príbuzný trh v archíve (SI chýba) → automat 8c preskočí, najviac 🟡;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vlastný model IBS (`enableImbEntry` = true, `enablePinBarEntry` = false, `enableEngulfingEntry` = false), zóny SD aj FVG (`enableZoneDetection` = true, `enableFvgTrading` = true, `enableIfvgTrading` = false), bez filtra objemu a špičky (`useVolumeFilter` = false, `spikeFilter` = false).

## Pevné parametre
**`enableZoneDetection` = true (SD zóny pevne zapnuté, 104_A bod 3 — jediný rozdiel oproti `mnq-ibsfvg`, ❌ WF 5. 12.; neladí sa ani nevypína)**, `enableFvgTrading` = true (default), `fvgMinSize` = 5, `useStructureFilter` = false, `zoneDetectionTF` = 5, seansy (sess2 NY, sess3 Londýn — burzové hodiny), `slBufferTicks` = 2, `maxDailyWins` = 5, `enableTrailing` = false, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.
Hodnoty v bodoch v texte vyššie sú z `mnq-ibsentry-p16` (MNQ); pre MGC platia hodnoty ZAKLAD_MGC kľúča `ibsentrymgc` (body prepočítané v kóde kópie, krok 3a.5).
Pre toto kolo (k17) platí časť „## Odchýlky od ZAKLADu“ nižšie (automat z nej robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `closeAtSessionEnd` = false — predvoľby testov „bez konca seansy“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú, s poznámkou **„najviac 🟡: 8c na MGC chýba (SI nemáme); kľúč je v `k0` trezoru B MGC (trezor ho videl, §1)“**; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim MGC: iný (štvrťroky mimo IQR L 1.1213–1.2651 %: 2020Q2, 2020Q3, 2020Q4, 2021Q1, 2021Q3, 2021Q4, 2022Q1, 2022Q2, 2022Q4; pokles B 21.6 % / L 10.9 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime MGC`.
