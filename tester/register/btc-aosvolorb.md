# Hypotéza `btc-aosvolorb`

*Výskumný prototyp z katalógu AOS Research 057–062 (používateľ 12. 12. 2026: „ďalší balík je v ibs“, „všetky pretestovať podľa smernice, klasika“). Riziko testu 1000 $ na obchod (§17), bez rodín (§18).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*AOS 061 Volatility ORB Research 1.0 (kľúč `aosvolorb`) na BTC. Krok 3a (nová hypotéza s ladením). Návrh 12. 12. 2026 (agent), schvaľuje používateľ.*

## Dôvod edge
Volatility: prah = open sviečky 9:30 NY × exp(±k·σ), σ = odchýlka denných log výnosov 20 dní (do včera); prvé zavretie za prahom 9:30–16:00 → vstup, jeden obchod za deň, výstup 16:00. Bez stopu (Pine). Vychádza z publikovanej štúdie: Lundström (2017), Day trading returns across volatility states; Holmberg, Lönnbark, Lundström, ORB.

## Zdroj
Pine skript používateľa `061_Volatility_ORB_SK_v1_0.pine` (katalóg AOS Research 057–062, 12. 12. 2026; Pine len lokálne, do repozitára nejde), port `tradebot/strategies/aosvolorb/` (spoločný rámec `aosfirsthalf/research.py`). Štúdia: Lundström (2017), Day trading returns across volatility states; Holmberg, Lönnbark, Lundström, ORB.

## Domovský trh (krok 3a.6)
**BTC** — katalóg AOS je písaný pre MNQ; na každom trhu §1 samostatná hypotéza (používateľ 12. 12. 2026). Prahy v % → nič sa neprepočítava.

## Štúdie a výskumy
Bez rodín (§18): **N = len pokusy tejto hypotézy** (`btc-aosvolorb.jsonl`). Stratégia je nová, legacy behy nemá.
Hypotéza vychádza z publikovanej štúdie (Lundström (2017), Day trading returns across volatility states; Holmberg, Lönnbark, Lundström, ORB), nie zo štúdie na našich dátach §1 (trezor ňou nebol videný).

## Východisko (krok 3a.1)
`tradebot/strategies/aosvolorb/configs/ZAKLAD_BTC.json` (predvolené hodnoty Pine).

## Mriežka
3 voľné parametre (stred = ZAKLAD_BTC):
1. `timeframe` {5m, **15m**, 30m} (čas zatvorenia sviečky v NY musí trafiť :00 a :30);
2. `len` 10–30, krok 5 (**20**; dni);
3. `k` 0,5–1,5, krok 0,25 (**1,0**).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis btc-aosvolorb --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
BTC (Binance `btcusdt_binance`).

## Obdobie L
BTC L 2019-09-08 – 2022-09-30 (§1; `--timerange 20190908-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status btc-aosvolorb` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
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
`useSL` = `useTP` = false (bez stopu, výstup časom), `trail` = `be` = false, `atrLen` = 14, `mult` = 1,5 (R pre veľkosť). Veľkosť pri teste z rizika 1000 $ na R = 1,5 × ATR (§17; `fixedQty` sa vypne samo); predloha stop nemá — port dá technický stop 50 R (odchýlka od predvolieb testov „SL vždy“, výstup je časom podľa štúdie).

## Výnimka
Žiadna (pod 50 obchodov za rok L sa nepovoľuje; dno 50 za rok, §16).

## Bonus za ekonomický dôvod
Vonkajší zdroj Lundström (2017), Day trading returns across volatility states; Holmberg, Lönnbark, Lundström, ORB, publikovaný pred prvým pohľadom na naše dáta.

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú; stratégia trezor B nevidela.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime BTC`.
