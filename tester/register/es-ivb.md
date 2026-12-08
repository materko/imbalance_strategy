# Hypotéza `es-ivb`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-ivb-p16` pre trh ES. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-ivb-p16`, stredy mriežky = ZAKLAD_ES (cenové polia prepočítané pomerom ZAKLAD_ES / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*IVB 1.0 (Initial Volatility Breakout) (Python predloha `ivb`) na ES. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Stlačený initial balance (prvých 30 min) a prieraz zavretím pri náraste objemu predchádza expanzii volatility v smere prierazu.

Na ES sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-ivb-p16`).

## Zdroj
Rust predloha IVB (prepis 1 : 1), port commit `2a4bfbe8a` (29. 10. 2026).

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-ivb-p16`: **MNQ — dôkaz z gitu:** `2a4bfbe8a` pridal jediný profil `ivb/configs/mnq_databento_5m.json` (správa commitu „na MNQ 5m“). Prahy v ATR → nič sa neprepočítava.

**ES nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_ES` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_ES.

## Štúdie a výskumy
Prevzaté z `mnq-ivb-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **113 227** (`legacy-ivb.jsonl`, kľúče ivb, ivbes, ivbmgc). Prieraz IB 9:30–10:00 je blízky myšlienke ORB (331 880) — C rozhodne, či sa zaráta (konzervatívne N = 445 107). Kľúč `ivb` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-orb`, `legacy-breakout`, `legacy-orb15`, `legacy-flashorb`, `legacy-vwaporb`, `legacy-onbiasorb`, `legacy-orbgap`, `legacy-ivb`
- Príbuzné hypotézy (§15): `es-breakout`, `mgc-mtkorb`, `mnq-breakout`, `mnq-flashorb`, `mnq-ivb`, `mnq-ivb-p16`, `mnq-onbiasorb`, `mnq-orb`, `mnq-orb15`, `mnq-vwaporb`

## Východisko (krok 3a.1)
`tradebot/strategies/ivb/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `ivb/configs/ZAKLAD_ES.json` e5118cc2c0e6dfd650f03b98877b94c05ccb2fce; `ivb/config.py` blob 1389644dfc85ad4ef013fd6d025ffc5c0a3fe830; `ivb/engine.py` blob e4a86965598b43314d5df05d9dfb53369faa026e
(posledný commit config/engine ac6fc88e3). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {3m, **5m**};
2. `maxContractionRatio` 0,7–1,0, krok 0,1 (**0,9**);
3. `volSurgeMult` 1,0–1,5, krok 0,1 (**1,1**);
4. `slAtrMult` 1,5–4,0 atr, krok 0,5 (**3,0**);
5. `tpAtrMult` 1,5–4,0 atr, krok 0,5 (**2,0**).
Väzba RR (predvoľby používateľa, RR nikdy pod 0,5): konfigurácia s tp / sl < 0,5 alebo > 2,0 sa nespúšťa a do rozpočtu sa nepočíta (ZAKLAD 2 / 3 = 0,67).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-ivb --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`sessionStart` = 930, `sessionEnd` = 1000, `entryWindowEnd` = 1600, `direction` = 0 (oba smery), `ibRangeLookback` = 10, `volAvgBars` = 5, `atrPeriod` = 14, `maxTradesPerDay` = 2, `flattenEod` = false (default), `riskDollar` = 500 (default), `fixedQty` = false, `leverage` = 1. Odchýlky od ZAKLADu nie sú (ZAKLAD už má 500 $ a bez konca seansy) — časť „## Odchýlky od ZAKLADu“ preto chýba.

Kontrolný beh sizingu 102_B (história webapp, poznámka „B hlavička: kontrola sizingu“): `20261206-142812-7a39d9` (MNQ 6–8/2020: p50 46 b, p90 64 b, max 75 b); `slAtrMult` 4,0 odhad p90 ~85 b = 170 $.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B ES (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
