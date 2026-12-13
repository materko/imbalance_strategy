# Hypotéza `btc-aoseuronight-r2`

*Kolo 2 (13. 12. 2026, používateľ „áno jasne“): pôvodná hypotéza mala voľný len TF — hyperopt nemal čo hľadať a plató nemá susedov. Pridaný ochranný stop podľa ATR ako ladené pole.*

*Výskumný prototyp z katalógu AOS Research 057–062 (používateľ 12. 12. 2026: „ďalší balík je v ibs“, „všetky pretestovať podľa smernice, klasika“). Riziko testu 1000 $ na obchod (§17), bez rodín (§18).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*AOS 059 European Overnight Drift Research 1.0 (kľúč `aoseuronight`) na BTC. Krok 3a (nová hypotéza s ladením). Návrh 12. 12. 2026 (agent), schvaľuje používateľ.*

## Dôvod edge
Session & Time: long na zavretí sviečky končiacej 2:00 NY, výstup 3:00. Len long, bez stopu (Pine). Vychádza z publikovanej štúdie: Boyarchenko, Larsen, Whelan (2021), The Overnight Drift in U.S. Equity Returns (NY Fed); aktualizácia 2026.

## Zdroj
Pine skript používateľa `059_European_Overnight_Drift_SK_v1_0.pine` (katalóg AOS Research 057–062, 12. 12. 2026; Pine len lokálne, do repozitára nejde), port `tradebot/strategies/aoseuronight/` (spoločný rámec `aosfirsthalf/research.py`). Štúdia: Boyarchenko, Larsen, Whelan (2021), The Overnight Drift in U.S. Equity Returns (NY Fed); aktualizácia 2026.

## Domovský trh (krok 3a.6)
**BTC** — katalóg AOS je písaný pre MNQ; na každom trhu §1 samostatná hypotéza (používateľ 12. 12. 2026). Prahy v % → nič sa neprepočítava.

## Štúdie a výskumy
Bez rodín (§18): **N = len pokusy tejto hypotézy** (`btc-aoseuronight-r2.jsonl`). Stratégia je nová, legacy behy nemá.
Hypotéza vychádza z publikovanej štúdie (Boyarchenko, Larsen, Whelan (2021), The Overnight Drift in U.S. Equity Returns (NY Fed); aktualizácia 2026), nie zo štúdie na našich dátach §1 (trezor ňou nebol videný).

## Východisko (krok 3a.1)
`tradebot/strategies/aoseuronight/configs/ZAKLAD_BTC.json` (predvolené hodnoty Pine).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `useSL` = true — ochranný stop `mult` × ATR pod vstupom (kolo 2; predloha Pine stop nemá, výstup časom ostáva)

## Mriežka
2 voľné parametre (stred = ZAKLAD_BTC):
1. `timeframe` {5m, **15m**, 30m} (vstup 2:00, výstup 3:00 NY).
2. `mult` 1,0–3,0, krok 0,5 (**1,5**; ochranný stop v ATR, `useSL` = true z odchýlky).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis btc-aoseuronight-r2 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
BTC (Binance `btcusdt_binance`).

## Obdobie L
BTC L 2019-09-08 – 2022-09-30 (§1; `--timerange 20190908-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status btc-aoseuronight-r2` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2019 (4 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 rokov L → 3);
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
- krok 8a trezor B BTC 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ETH (`RELATED`), prahy v ATR sa neprepočítavajú, bodové polia prepočíta automat pomerom ZAKLAD; PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí sviečky v čase signálu (ako Pine `process_orders_on_close`), bez potvrdenia IBS / pin bar.

## Pevné parametre
`useTP` = false (výstup časom alebo na stope podľa ATR), `trail` = `be` = false, `atrLen` = 14, len long (Pine). Veľkosť pri teste z rizika 1000 $ na R = `mult` × ATR = vzdialenosť stopu (§17; `fixedQty` sa vypne samo).

## Výnimka
Žiadna (pod 50 obchodov za rok L sa nepovoľuje; dno 50 za rok, §16).

## Bonus za ekonomický dôvod
Vonkajší zdroj Boyarchenko, Larsen, Whelan (2021), The Overnight Drift in U.S. Equity Returns (NY Fed); aktualizácia 2026, publikovaný pred prvým pohľadom na naše dáta.

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú; stratégia trezor B nevidela.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime BTC`.
