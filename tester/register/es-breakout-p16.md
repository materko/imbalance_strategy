# Hypotéza `es-breakout-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `es-breakout`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Breakout — prieraz prvej 5m sviečky NY openu na ES. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026, kolo 2 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`, 96_A N2: rodinu menoval používateľ pre ES, POKRACOVANIE r. 63–64),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`; rozhodnutie používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Prvá 5-minútová sviečka po 9:30 NY sústreďuje informáciu z noci a otváracích príkazov; zavretie za jej hranicou nesie
intradenné momentum v smere prierazu (myšlienka ORB, napr. Zarattini–Aziz 2023 na QQQ — staršie ako zdroj, ale nie
pred naším pohľadom na dáta, A15).

## Zdroj
Zadanie používateľa, port commit `2db3f4980` (20. 9. 2026, „prerazenie prvej sviečky newyorského openu“), výklad
`tradebot/strategies/breakout/docs/VYSVETLIVKA.md`. Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**MNQ (NAS100) — dôkaz z gitu:** commit `2db3f4980` pridal len profily `breakout/configs/nas100_dukascopy_{3m,1m_limit}.json`
(NAS100 = MNQ). ES nie je domovský trh; hypotézu na ES menoval používateľ 5. 12. 2026. Prahy v ATR / % (žiadne pole v bodoch)
→ na ES sa nič neprepočítava, preklad NQ → ES je len zmena nástroja.

## Štúdie a výskumy
- N rodiny (§15): `legacy-breakout`
- Príbuzné hypotézy (§15): `es-breakout`
Hypotéza nevychádza zo štúdie. **Myšlienka ORB (81_C, 96_A N2):** N = `breakout` 16 (`legacy-breakout.jsonl`) + ORB rodiny
`orb` 16 033, `orb15` 89 377, `flashorb` 172 325, `vwaporb` 24 969, `onbiasorb` 29 159, `orbgap` 1 = **331 880** (ako `mnq-orb`;
`legacy-*.jsonl`) + všetky pokusy `mnq-orb`. Kľúč `breakout` nie je v `k0` trezoru B ES (`vaults.json`: je v k0 MNQ, MYM, MGC, 6E,
BTC) — trezor ES rodina nevidela.

## Východisko (krok 3a.1)
`tradebot/strategies/breakout/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `breakout/configs/ZAKLAD_ES.json` 20d28d3b69ece698e97b8759692c318e41906c0e; `breakout/config.py` blob d8a0f1bd2cb1b4f83a982dfb43f39ea585f52a8f; `breakout/engine.py` blob d18c609fd41e24912b2c1d253145ab7c6a545f07
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {**3m**, 5m} (otváracia sviečka ide z informatívneho TF 5m, na oboch grafoch je tá istá; 1m graf nie);
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5);
3. `entryWindowMinutes` 30–180, krok 30 (**90**);
4. `minRangePct` 0,0–0,2, krok 0,05 (**0,0**; filter šírky otváracej sviečky zo zdroja — príliš malá sa neobchoduje);
5. `minClosePosPct` 0–75, krok 25 (**0**).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-breakout --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 331 880 + pokusy `mnq-orb` + všetky pokusy tejto hypotézy), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B ES 2010-06-06 – 2014-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 11 (`vaults.json`, 5. 12. 2026); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L MYM (`RELATED`), prahy v ATR / % sa neprepočítavajú; PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí prierazovej sviečky (`orderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`sessionStartH` = 9, `sessionStartM` = 30, `openingMinutes` = 5 (myšlienka zdroja), `sessionEndH` = 15, `sessionEndM` = 55,
`weekdaysOnly` = true, `tradeDirection` = both, `breakBufferAtr` = 0, `maxTradesPerDay` = 1, `maxRangePct` = 10 (vypnuté),
`useVolumeFilter` = false, `atrLen` = 14, `slBufferAtr` = 0, `enableTrailing` = false, `legacyPineSizing` = false,
`minSlDistance` = 0, `fixedQty` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100; 500 $ = 10 b ES; známe obmedzenie nižšie
- `closeAtSessionEnd` = false — predvoľby testov „bez konca seansy“ (§0); zatvorenie na konci seansy z VYSVETLIVKY sa neberie

**Známe obmedzenie (sizing):** SL = vzdialenosť zavretia prierazovej sviečky od opačnej hrany otváracej 5m sviečky.
Rozdelenie SL zmerané **bez PnL** priamo zo sviečok ES na L (2015-01-01 – 2025-09-03, 2 747 dní so signálom, 3m graf,
okno 9:35–11:05, 5. 12. 2026, agent B): p50 7 b, p90 16,75 b, p95 21,25 b → pri 500 $ (10 b) prežije **~70 %**, ~30 %
signálov (dni so širokým openom) sizing zahodí — skrytý filter šírky otváracej sviečky. Parameter, ktorý by to robil
výslovne, je `maxRangePct` (v % ceny, nie v $), stredom mriežky ostáva vypnutý. Zadať / nezadať rozhoduje používateľ.
Kontrolný beh sizingu (backtest) pre túto hypotézu nebol.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou (`legacy-breakout.jsonl`, 16); zdroj nie je publikovaný
pred naším prvým pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Žiadne zvláštne. Pri výsledku uvádzať, že sizing 500 $ zahodí ~30 % signálov (dni so širokým openom).

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
