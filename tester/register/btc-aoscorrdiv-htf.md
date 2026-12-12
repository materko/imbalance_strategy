# Hypotéza `btc-aoscorrdiv-htf`

*Vlna na väčšom TF (používateľ 12. 12. 2026: „spusti ďalšiu vlnu testovania, ale na väčšom TF, tam sa treba zamerať na tých stratégiách“). Rovnaká stratégia ako `btc-aoscorrdiv`, iná mriežka TF — samostatná hypotéza.*

*Nová stratégia z katalógu AOS 022–056 (používateľ 12. 12. 2026: „áno choď“, „nvda by tam malo byť“ (intermarket s referenciou ES alebo NVDA z 1m skladu), „všetky pretestovať podľa smernice, klasika“). Riziko testu 1000 $ na obchod (§17), bez rodín (§18).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*AOS 041 Correlation Divergence Pro 1.0 (kľúč `aoscorrdiv`) na BTC. Krok 3a (nová hypotéza s ladením). Návrh 12. 12. 2026 (agent), schvaľuje používateľ.*

## Dôvod edge
Intermarket (vzťahy medzi inštrumentmi): korelácia zmien grafu a referencie za 30 sviečok (predošlý bar) > 0,5, ROC(30) grafu < 0 a ROC(30) referencie prekríži 0 nahor → long; zrkadlovo short. Všeobecné tvrdenie, bez citovanej štúdie.

## Zdroj
Referenčný trh `refData`: ES (na ES grafe MNQ) z 1m skladu, podržaný na poslednej hodnote. Pine skript používateľa `041_Correlation_Divergence_Pro_SK_v1_0.pine` (katalóg AOS 022–056, 12. 12. 2026; Pine len lokálne, do repozitára nejde), port `tradebot/strategies/aoscorrdiv/` (spoločný rámec `aosdonchian/frame.py`).

## Domovský trh (krok 3a.6)
**BTC** — katalóg AOS je písaný pre MNQ; na každom trhu §1 samostatná hypotéza (používateľ 12. 12. 2026). Prahy v ATR / tickoch / % → nič sa neprepočítava.

## Štúdie a výskumy
Bez rodín (§18): **N = len pokusy tejto hypotézy** (`btc-aoscorrdiv-htf.jsonl`). Stratégia je nová, legacy behy nemá.
Hypotéza nevychádza zo štúdie.

## Východisko (krok 3a.1)
`tradebot/strategies/aoscorrdiv/configs/ZAKLAD_BTC.json` (predvolené hodnoty Pine).

## Mriežka
4 voľné parametre (stred = ZAKLAD_BTC):
1. `timeframe` {2h, **4h**, 1d} (vlna na väčšom TF);
2. `n` 10–50, krok 10 (**30**);
3. `m` 0,3–0,7, krok 0,1 (**0,5**; min. korelácia);
4. `trailN` 1–5, krok 1 (**1**; trailing za low / high posledných N sviečok).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis btc-aoscorrdiv-htf --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
BTC (Binance `btcusdt_binance`).

## Obdobie L
BTC L 2019-09-08 – 2022-09-30 (§1; `--timerange 20190908-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status btc-aoscorrdiv-htf` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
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
Vybrané vopred, neladí sa: vstup **market** na zavretí signálnej sviečky (ako Pine `process_orders_on_close`), bez potvrdenia IBS / pin bar.

## Pevné parametre
`bodyOn` = `atrOn` = false, `slMode` = Sviečka, `buffer` = 1, `mode` = Sviečky, `useTP` = false, `be` = false, `useSession` = true 8:00–23:45 Bratislava. Veľkosť pri teste z rizika 1000 $ (§17; `fixedQty` sa vypne samo).
**Trailing za sviečky bez cieľa** je odchýlka od predvolieb testov „bez trailingu“ a od pravidla RR 0,5–2,0 — rozhodnutie používateľa 12. 12. 2026 (ako AOS 005/006): trailing je predvolený výstup v Pine.

## Výnimka
Žiadna (pod 50 obchodov za rok L sa nepovoľuje; dno 50 za rok, §16).

## Výnimka z odolnosti
**Vstup o sviečku neskôr** (krok 9) sa nehodnotí — výnimka schválená používateľom 12. 12. 2026 („udeľujem výnimku na test o sviečku neskôr“, pre stratégie so stopom za signálnou sviečkou): oneskorený vstup býva už za stopom. Ostatné kontroly kroku 9 (2× náklad, tercily ATR) platia.

## Bonus za ekonomický dôvod
Žiadny (dôvod edge je všeobecný, bez zdroja).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú; stratégia trezor B nevidela.

## Iný režim
- režim BTC: iný (štvrťroky mimo IQR L 4.6842–5.6018 %: 2022Q4, 2023Q1, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q3, 2024Q4, 2025Q1, 2025Q2, 2025Q3; pokles B 28.1 % / L 72.7 %; tester.register regime 2026-12-06)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime BTC`.
