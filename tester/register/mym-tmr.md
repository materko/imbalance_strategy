# Hypotéza `mym-tmr`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-tmr-p16` pre trh MYM. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-tmr-p16`, stredy mriežky = ZAKLAD_MYM (cenové polia prepočítané pomerom ZAKLAD_MYM / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*`tmr` na MYM. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Po červenom piatku sa index začiatkom týždňa vracia (krátkodobý návrat k priemeru).

Na MYM sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-tmr-p16`).

## Zdroj
Port Rust `TMeanReversion` (roboquant šablóna 3), commit `ac6fc88e3` (31. 10. 2026).

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-tmr-p16`: **MNQ — dôkaz z gitu:** commit `ac6fc88e3` pridal jediný profil `tmr/configs/mnq_databento_15m.json`.

**MYM nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_MYM` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_MYM.

## Štúdie a výskumy
Prevzaté z `mnq-tmr-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **41 452** (`legacy-tmr.jsonl`, kľúče tmr, tmrbtc, tmres, tmrmgc, tmrmym). Kľúč je v `k0` trezoru B MNQ.
- N rodiny (§15): `legacy-tmr`
- Príbuzné hypotézy (§15): `mnq-tmr`, `mnq-tmr-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/tmr/configs/ZAKLAD_MYM.json` (predvolené hodnoty kódu, `_timeframe` 15m), commit c5cd4fca2,
git blob `tmr/configs/ZAKLAD_MYM.json` aed5d314a08584fe584cf26afb0a32dbe907e79f; `tmr/config.py` blob 5b8736ccaef42b3ddd77615431055f9e91d2a605; `tmr/engine.py` blob 0cf0512a7a70e3436105a22646a8f4bb2a247b77
(posledný commit config/engine ac6fc88e3). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
3 voľné parametre (stred = ZAKLAD_MYM + odchýlky):
1. `timeframe` {**15m**, 1h};
2. `exitDay` 2–4, krok 1 (**3**);
3. `requireRedFriday` {true, false}.
`entryHour` = 17 a `exitHour` = 20 (UTC) pevné. **Známa vada predlohy (104_A H1):** hodiny sú v UTC bez letného času, config
čas NY nevie → 17:00 UTC je 13:00 NY v lete a 12:00 NY v zime, 20:00 UTC je 16:00 / 15:00 NY. Ladenie hodín by volilo polovicu
roka, nie trh, preto sa neladia; výsledok nesie túto vadu.
Stop ani cieľ nie je (výstup časom = myšlienka) → RR nie je pole; pravidlo RR overí C. Voľné polia sú hodiny a dni — riziko „náhodnej hodiny“ (92_B), plató to musí ukázať.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mym-tmr --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MYM (Databento `mym_databento`).

## Obdobie L
MYM L 2019-06-02 – 2022-09-30 (§1; `--timerange 20190602-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2019 (7 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky/rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MYM 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L ES (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`entryDay` = 1, `entryMinute`, `exitMinute` = 0, `checkMarketHours` = false, `stopPct` = 0, `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu nie sú (ZAKLAD už spĺňa riziko 500 $, bez trailingu a konca seansy) — časť „## Odchýlky od ZAKLADu“ preto chýba.
Sizing: `fixedQty` = true (ZAKLAD) → 1 kontrakt, strop `riskDollar` sa neuplatní a nič nezahodí (ako `mnq-silverbullet`); SL × hodnota bodu je informácia. Bez stopu R nie je definované — krok 9 a RR overí C.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): nebol (bez stopu nie je čo merať). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B MYM (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim MYM: iný (štvrťroky mimo IQR L 0.8651–1.6168 %: 2022Q4, 2023Q3, 2024Q1, 2024Q4; pokles B 17.6 % / L 38.2 %; tester.register regime 2026-12-08)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
