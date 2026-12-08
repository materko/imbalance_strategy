# Hypotéza `mnq-m2`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `es-m2-p16` pre trh MNQ. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `es-m2-p16`, stredy mriežky = ZAKLAD_MNQ (cenové polia prepočítané pomerom ZAKLAD_MNQ / ZAKLAD_ES). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*`m2` na MNQ. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Posledná opačná sviečka pred impulzom je miesto, kde čakajú objednávky, ktoré pohyb spustili; návrat k jej hrane v smere trendu EMA je lacný vstup s krátkym stopom za ňou.

Na MNQ sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `es-m2-p16`).

## Zdroj
Podklady používateľa `METODA_2.pdf`, `LTA - metoda2.pdf`, `m2 - advanced` (28. 10. 2026), port commit `61d88a5dd`.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `es-m2-p16`: **ES — dôkaz z gitu a configu:** commit `61d88a5dd` pridal jediný profil `m2/configs/es_databento_1m.json`; `m2/config.py:12` „trend (advanced, ES 1m)“.

**MNQ nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_MNQ` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_MNQ.

## Štúdie a výskumy
Prevzaté z `es-m2-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **79 526** (`legacy-m2.jsonl`, kľúče m2, m2eur, m2mgc, m2mnq). Kľúč `m2` **nie je** v `k0` trezoru B ES (`vaults.json`: ibsentryesnet, nyvaesnet, orbnet) — trezor ES rodina nevidela.
- N rodiny (§15): `legacy-m2`
- Príbuzné hypotézy (§15): `es-m2`, `es-m2-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/m2/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 1m), commit c5cd4fca2,
git blob `m2/configs/ZAKLAD_MNQ.json` d9112d178ce8e113ae6419d894ecdc7844f79ff4; `m2/config.py` blob 3f333aea8f8c5b453efc353f5a35ab906e8e5ea2; `m2/engine.py` blob a7adaed4b750bf9c2e7c801729f930077783b55e
(posledný commit config/engine 78cca1222). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ + odchýlky):
1. `timeframe` {**1m**, 2m, 3m};
2. `ema1` 10–30, krok 5 (**20**);
3. `slTicks` 4–20, krok 4 (**4**; ZAKLAD_MNQ 4 ticky = 1 b ES × pomer ATR 4,17; rozsah ES 1–5 t × 4);
4. `minImpulseAtr` 0,0–1,0, krok 0,25 (**0,0**);
5. `rrRatio` 0,5–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-m2 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
Vybrané vopred, neladí sa: vstup podľa ZAKLADu (`entryOrderType` = market, potvrdenie telom podľa podkladu), bez IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky vrstvy vstupov (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
Trend EMA (`useEmaTrend` = true, `ema2…ema5`), `allowLong`, `allowShort` = true, `useWindow` = false, `maxTradesPerDay` = 0, `limitMaxBars` = 0, `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu nie sú (ZAKLAD už spĺňa riziko 500 $, bez trailingu a konca seansy) — časť „## Odchýlky od ZAKLADu“ preto chýba.
Sizing: ZAKLAD už má `riskDollar` = 500 (nie je odchýlka); SL za M2 p50 50 $ (1 b), p90 100 $, max 300 $ → prežije 100 %. (Sizing z `es-m2-p16`, platí pre ES; na MNQ dáva riziko 1000 $ test §17.) ~950 obchodov za 2 mesiace (1m) — počet nie je obmedzenie, náklad áno.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-142728-5ddb90` (ES 1–2/2019). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Najviac 🟡: trezor B MNQ je vyčerpaný (k≈160) a dáta NQ 2010+ nemáme (rozhodnutie používateľa 5. 12. 2026); ✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
