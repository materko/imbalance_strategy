# Hypotéza `es-structure`

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Štruktúra trhu (CHoCH) na ES. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B, podklad A `.nightsearch/kritika/78_A_kandidati.md`),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil
(`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie
používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Zlom štruktúry (CHoCH — prvé prerazenie posledného swingu proti doterajšiemu smeru) značí, že jedna strana sa vyčerpala
a stopky za swingom sa spustili; vstup v smere novej štruktúry chytá prvú časť obratu. Dôvod je slabý, ale lacný
a mechanický (swing definovaný pravidlom, potvrdený až `swingRight` barov po vzniku).

## Zdroj
Vlastný archetyp TradeBotu, Pine `tradebot/strategies/structure/docs/sources/structure.pine` (zdroj pravdy defaultov,
parita `tester/tests/test_pine_parity.py`), commit `57f8424a3` (10. 9. 2026). Vonkajší publikovaný zdroj s výsledkami
nie je (ICT/SMC metodika bez čísel).

## Domovský trh (krok 3a.6, A2)
**BTC — dôkaz z gitu áno:** commit `57f8424a3` pridal config spolu s jediným profilom
`structure/configs/binance_btcusdt_5m.json` (Freqtrade vetva, `sessionTZ` UTC, `useSession` false). Predvolené hodnoty
sa od `57f8424a3` nezmenili (`git diff 57f8424a3 HEAD -- tradebot/strategies/structure/config.py`: len vrstvy
`07787ff0c`, `eb6ddc491`, `0cce8cc4a`, všetky vypnuté). Cenové prahy sú v ATR (`minSwingSize`, `slBuffer`), žiadne
abs/ticks pole → na ES sa nič neprepočítava (pomer ATR netreba, 25_B „bez_bodov“).

## Štúdie a výskumy
Hypotéza nevychádza zo žiadnej štúdie. ES videla štúdia S&P 500 (2019–2026, iCloud) a klzáky (2016–2026) — trezor
ES 2010–14 nevidela ani jedna. N rodiny = 12 (`tester/register/legacy-structure.jsonl`, `legacy-all` 4. 12. 2026;
`outside_history` prázdne — gl/hyper state z Mac mini nie sú v repe, N je dolný odhad, A14).

## Východisko (krok 3a.1)
`tradebot/strategies/structure/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `structure/configs/ZAKLAD_ES.json` a24ad93ecbf1fe2a99826015d66b00182ce3abee; `structure/config.py` blob fecaf0727d4399bc6e0113f1b353c916ca0d0c15; `structure/engine.py` blob 4add769203dd18f4e758c713fee957e6146b1985
(posledný commit 014ff3e4a). Hlavička pripína HEAD 6393e7723; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {3m, **5m**, 15m};
2. `swingLeft` 3–8, krok 1 (**5**);
3. `swingRight` 3–8, krok 1 (**5**) — ladí sa **spolu so `swingLeft`** (swingLeft = swingRight), v registri sú to 2 polia;
4. `minSwingSize` 0,0–1,0 atr, krok 0,25 (**0,0**);
5. `rrRatio` 1,0–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa — ZAKLAD je na hornej hranici,
   vyšší RR sa neskúša).

Rozpočet (§2, A17): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-structure --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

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
Vybrané vopred, neladí sa: vstup **market** na zavretí signálnej sviečky (`entryOrderType` = market), **bez** potvrdenia
IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`entryMode` = choch, `tradeDirection` = both, `exitMode` = rr, `slMode` = swing, `slBuffer` = 0,1 atr, `slAtrMult` = 1,5,
`maxBars` = 0, `atrLen` = 14, `useSession` = false (obchoduje sa celá seansa CME, aj noc), `sessionTZ`, `riskDollar` = 100,
`leverage` = 1, `entryOrderType`, `entryConfirm`, `trendFilter`, `volFilter`, `spikeFilter`.
**Trailing ani zatvorenie na konci seansy stratégia nemá** (výstup len SL / TP v RR); nič sa nevypína.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
