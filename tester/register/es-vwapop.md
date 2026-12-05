# Hypotéza `es-vwapop`

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Prvý pullback k VWAP v smere driftu (VWAP OP) na ES. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B, podklad A `.nightsearch/kritika/78_A_kandidati.md`),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil
(`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie
používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
VWAP je referenčná cena inštitucionálnych exekúcií; keď sa VWAP vyššieho TF (15m) od otvorenia posúva jedným smerom,
prvý návrat ceny k nemu je miesto, kde dopĺňajú pozície tí, čo obchodujú proti VWAP. Vstup na prvom pullbacku v smere
driftu zachytáva pokračovanie toku objednávok v ten deň.

## Zdroj
Pine v6 „Drift VWAP Pullback“ (IQCapital, video „This VWAP Strategy Has a 93.6% Chance of Getting You Funded“), doslovný
port v commite `caff4c878` (30. 9. 2026), Pine `tradebot/strategies/vwapop/docs/sources/vwap_op.pine`.

## Domovský trh (krok 3a.6, A2)
**NQ — dôkaz áno (Pine):** `vwap_op.pine` r. 8 „5m graf NQ, VWAP z 15m ukotvený na 9:30 ET“. Predvolené hodnoty = Pine
a od `caff4c878` sa nezmenili (`f64202175` pridal len `reverse` = false a profil). Prahy sú v ATR (`driftAtr`, `tolAtr`,
`slAtr`) → na ES sa nič neprepočítava. ES nie je domovský trh; preklad NQ → ES je len zmena nástroja.

## Štúdie a výskumy
Hypotéza nevychádza zo žiadnej štúdie. ES videla štúdia S&P 500 (2019–2026) a klzáky (2016–2026), trezor ES 2010–14
nie. N rodiny = 13 (`legacy-vwapop.jsonl`, dolný odhad, A14).

## Východisko (krok 3a.1)
`tradebot/strategies/vwapop/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `vwapop/configs/ZAKLAD_ES.json` fcfe291c0878d76f88cfcd0c42f8e5c2d32371c6; `vwapop/config.py` blob e9d3bccffabdd186a41b5af1bc69663a00bb36b6; `vwapop/engine.py` blob f2480b41c304f1a7ce31083e13e4e440e39c6cfd
(posledný commit f64202175). Hlavička pripína HEAD 6393e7723; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {3m, **5m**, 15m} — `htf` = 15 musí byť násobkom TF grafu, preto nie 10m z návrhu A;
2. `driftAtr` 0,0–0,3 atr, krok 0,05 (**0,10**);
3. `tolAtr` 0,05–0,30 atr, krok 0,05 (**0,10**);
4. `slAtr` 0,3–1,0 atr, krok 0,1 (**0,5**);
5. `rr` 0,5–2,0, krok 0,25 (**2,0**, horná hranica predvolieb používateľa).

Rozpočet (§2, A17): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-vwapop --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). Rok 2025
pomerne (8 mesiacov). WF V2 24/6 na L. Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03
len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica (žiadna sa nezmierňuje):
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L (C# port stratégia nemá);
- krok 3: ZAKLAD na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌;
- krok 4: ≥ 75 obchodov v **každom** roku L (neúplný rok pomerne), kandidát PF na L ≥ 1,25 a žiadny rok L pod 0,95;
  cieľ hľadania `break_even` (alebo PF a najhorší rok), nikdy WR;
- krok 5 plató: každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF, minimum
  ≥ 0,70; vyberá sa stred plató;
- krok 6 WF V2 24/6 na L (raz): `wf_pf_min` = 1,15, `wfe_min` = 0,5, `wf_positive_min` = 0,75;
- krok 7: `dsr_neff_min` = 0,95, `dsr_n_min` = 0,50 (N = N rodiny z `legacy-*.jsonl` + všetky pokusy tejto hypotézy),
  `pbo_max` = 0,20, `pf_haircut_min` = 1,10, `sortino_min` = 1,0 (z WF OOS); break-even ≥ 2× náklad §3;
- krok 8c: na L MYM bez zmeny parametrov (prahy v ATR): PF ≥ 0,95, inak ❌;
- krok 8 trezor B ES (raz, zámok): t ≥ t_req pre k pri otvorení (dnes k0 = 11 → t_req ≈ 2,84; každá ďalšia
  otvorená hypotéza trhu ho zvyšuje), `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 /
  `vault_trades_green` = 200;
- krok 9 na L: 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily ATR(20): žiadny pod 0,90
  a žiadny nenesie > 60 % zisku;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na dotyku VWAP podľa Pine (`entryOrderType` = market), **bez** potvrdenia
IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`htf` = 15, `rthSess` = 0930-1600, `driftLen` = 2, `needSide` = true, `needClose` = true, `firstOnly` = true,
`maxTrades` = 2, `tradeWin` = 0945-1530, `allowLong`, `allowShort` = true, `useBE` = false, `closeEOD` = false,
`flatTime`, `riskDollar` = 100, `legacyPineSizing` = false, `minSlDistance` = 0, `reverse` = false, `leverage` = 1,
`entryOrderType`, `entryConfirm`, `trendFilter`, `volFilter`, `spikeFilter`.
**Trailing (breakeven `useBE`) aj zatvorenie na konci dňa (`closeEOD`) sú v defaulte vypnuté** a ostávajú vypnuté.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
