# Hypotéza `mnq-fvgpolarity-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `mnq-fvgpolarity-p16`; `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*FVG POLARITY (kľúč `fvgpolarity`) na MNQ. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Fair value gap je úsek, cez ktorý cena prešla jedným smerom bez obchodov na druhej strane — nevyplnený tok objednávok.
Cena sa k medzere vracia a jej hrana pôsobí ako podpora/odpor (polarita); vstup market hneď po vzniku FVG s cieľom
na dotyk jeho hrany a pevným stopom v bodoch.

## Zdroj
Zadanie používateľa (15m, TP na dotyk FVG, SL 20 bodov), commit `50ecbf615` (1. 10. 2026) „Overené na MNQ 15m“.

## Domovský trh (krok 3a.6)
**MNQ — dôkaz áno (zadanie + git):** `fvgpolarity/config.py` r. 7–8 „v bodoch ceny … lebo tak ich zadal používateľ
a obchoduje MNQ“; commit `50ecbf615`. Predvolené hodnoty sa od `50ecbf615` nezmenili (len vypnuté vrstvy). Body ostávajú
ako v kóde (trh = domov). **Výhrada A16:** zadanie vzniklo pri obchodovaní MNQ v 2026, teda pri pohľade na rok A / C
(nie na L ani trezor B) — formálne nie je štúdia; rozhodne C / používateľ.

## Štúdie a výskumy
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`mnq-fvgpolarity-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Hypotéza nevychádza zo štúdie; štúdia trhu MNQ v §1 nie je uvedená v zdrojovej hlavičke.

## Východisko (krok 3a.1)
`tradebot/strategies/fvgpolarity/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu kľúča `fvgpolarity`), git blob `fvgpolarity/configs/ZAKLAD_MNQ.json` aaaf319a7876ef85a172ef237528c9cc1fcd1699; `fvgpolarity/config.py` blob be1289c5ba8f560e7621ee42dfcae606586c9ad4; `fvgpolarity/engine.py` blob c3e82ec6545b45d9823bed9c3369147ee2911c03.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ, body MNQ = abs v jednotke poľa):
1. `timeframe` {5m, **15m**, 30m};
2. `slPoints` 10–40 abs, krok 5 (**20**);
3. `fvgMinSize` 0–10 abs, krok 2,5 (**0**);
4. `fvgMaxSize` {**0**, 30, 60, 100} abs (0 = bez obmedzenia);
5. `tpLevel` {**near**, far}.
**RR nie je parameter** (cieľ = hrana FVG, stop pevný v bodoch), RR obchodu sa mení. Používateľ 5. 12. 2026: bez zmeny kódu; **priemerné RR obchodov sa meria na L a musí byť v 0,5–2,0, inak hypotéza neprejde (❌)**.

Rozpočet (§2, A17): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis mnq-fvgpolarity-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status mnq-fvgpolarity-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 rokov L → 3);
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
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí sviečky, ktorá FVG vytvorila (`entryOrderType` = market),
**bez** potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`tradeDirection` = both, `atrLen` = 14, `riskDollar` = 100, `tickDollarValue`, `legacyPineSizing` = false,
`minSlDistance` = 0, `leverage` = 1, `entryOrderType`, `entryConfirm`, `trendFilter`, `volFilter`, `spikeFilter`.
**Trailing ani zatvorenie na konci seansy stratégia nemá** (výstup SL / TP); nič sa nevypína.
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú, s poznámkou **„najviac 🟡: kľúč je v `k0` trezoru B MNQ (trezor ho videl, §1)“**; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime MNQ`.
