# Hypotéza `es-m2-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `es-m2`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*METODA 2 (posledná opačná sviečka pred pohybom, limitka na jej hrane) na ES. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Posledná opačná sviečka pred impulzom je miesto, kde čakajú objednávky, ktoré pohyb spustili; návrat k jej hrane v smere trendu EMA je lacný vstup s krátkym stopom za ňou.

## Zdroj
Podklady používateľa `METODA_2.pdf`, `LTA - metoda2.pdf`, `m2 - advanced` (28. 10. 2026), port commit `61d88a5dd`.

## Domovský trh (krok 3a.6)
**ES — dôkaz z gitu a configu:** commit `61d88a5dd` pridal jediný profil `m2/configs/es_databento_1m.json`; `m2/config.py:12` „trend (advanced, ES 1m)“.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **79 526** (`legacy-m2.jsonl`, kľúče m2, m2eur, m2mgc, m2mnq). Kľúč `m2` **nie je** v `k0` trezoru B ES (`vaults.json`: ibsentryesnet, nyvaesnet, orbnet) — trezor ES rodina nevidela.
- N rodiny (§15): `legacy-m2`
- Príbuzné hypotézy (§15): `es-m2`

## Východisko (krok 3a.1)
`tradebot/strategies/m2/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `m2/configs/ZAKLAD_ES.json` 4f6abc92c8bb905b0f465693a21c67265bf70869; `m2/config.py` blob 3f333aea8f8c5b453efc353f5a35ab906e8e5ea2; `m2/engine.py` blob a7adaed4b750bf9c2e7c801729f930077783b55e
(posledný commit config/engine 78cca1222). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES + odchýlky):
1. `timeframe` {**1m**, 2m, 3m};
2. `ema1` 10–30, krok 5 (**20**);
3. `slTicks` 1–5, krok 1 (**1**);
4. `minImpulseAtr` 0,0–1,0, krok 0,25 (**0,0**);
5. `rrRatio` 0,5–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-m2 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B ES 2010-06-06 – 2014-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 11 (`vaults.json`); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup podľa ZAKLADu (`entryOrderType` = market, potvrdenie telom podľa podkladu), bez IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky vrstvy vstupov (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
Trend EMA (`useEmaTrend` = true, `ema2…ema5`), `allowLong`, `allowShort` = true, `useWindow` = false, `maxTradesPerDay` = 0, `limitMaxBars` = 0, `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu nie sú (ZAKLAD už spĺňa riziko 500 $, bez trailingu a konca seansy) — časť „## Odchýlky od ZAKLADu“ preto chýba.
Sizing: ZAKLAD už má `riskDollar` = 500 (nie je odchýlka); SL za M2 p50 50 $ (1 b), p90 100 $, max 300 $ → prežije 100 %. Pri `slTicks` 5 +1,25 b, stále ≤ 500 $. ~950 obchodov za 2 mesiace (1m) — počet nie je obmedzenie, náklad áno.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-142728-5ddb90` (ES 1–2/2019). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou.

## Označenie výsledkov
Žiadne zvláštne (domov z dôkazu, trezor ES rodina nevidela → ✅ je možné cez trezor B).

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
