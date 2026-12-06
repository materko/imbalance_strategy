# Hypotéza `mnq-fvgpolarity-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-fvgpolarity`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*FVG POLARITY — market k práve vzniknutému FVG na MNQ. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B, podklad A `.nightsearch/kritika/78_A_kandidati.md`),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil
(`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie
používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Fair value gap je úsek, cez ktorý cena prešla jedným smerom bez obchodov na druhej strane — nevyplnený tok objednávok.
Cena sa k medzere vracia a jej hrana pôsobí ako podpora/odpor (polarita); vstup market hneď po vzniku FVG s cieľom
na dotyk jeho hrany a pevným stopom v bodoch.

## Zdroj
Zadanie používateľa (15m, TP na dotyk FVG, SL 20 bodov), commit `50ecbf615` (1. 10. 2026) „Overené na MNQ 15m“.

## Domovský trh (krok 3a.6, A2)
**MNQ — dôkaz áno (zadanie + git):** `fvgpolarity/config.py` r. 7–8 „v bodoch ceny … lebo tak ich zadal používateľ
a obchoduje MNQ“; commit `50ecbf615`. Predvolené hodnoty sa od `50ecbf615` nezmenili (len vypnuté vrstvy). Body ostávajú
ako v kóde (trh = domov). **Výhrada A16:** zadanie vzniklo pri obchodovaní MNQ v 2026, teda pri pohľade na rok A / C
(nie na L ani trezor B) — formálne nie je štúdia; rozhodne C / používateľ.

## Štúdie a výskumy
- N rodiny (§15): `legacy-fvgpolarity`
- Príbuzné hypotézy (§15): `mnq-fvgpolarity`
Hypotéza nevychádza zo žiadnej štúdie. MNQ 2019–2026 videla štúdia Nasdaq (iCloud) aj klzáky — trezor B MNQ
2022-10 – 2025-09 je nimi a ladením iných rodín vyčerpaný (k0 165). N rodiny = 98 (`legacy-fvgpolarity.jsonl`
spolu s `fvgpolaritymgc`, dolný odhad, A14).

## Východisko (krok 3a.1)
`tradebot/strategies/fvgpolarity/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 15m), commit c5cd4fca2,
git blob `fvgpolarity/configs/ZAKLAD_MNQ.json` aaaf319a7876ef85a172ef237528c9cc1fcd1699; `fvgpolarity/config.py` blob be1289c5ba8f560e7621ee42dfcae606586c9ad4; `fvgpolarity/engine.py` blob c3e82ec6545b45d9823bed9c3369147ee2911c03
(posledný commit 50ecbf615). Hlavička pripína HEAD 6393e7723; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ, body MNQ = abs v jednotke poľa):
1. `timeframe` {5m, **15m**, 30m};
2. `slPoints` 10–40 abs, krok 5 (**20**);
3. `fvgMinSize` 0–10 abs, krok 2,5 (**0**);
4. `fvgMaxSize` {**0**, 30, 60, 100} abs (0 = bez obmedzenia);
5. `tpLevel` {**near**, far}.
**RR nie je parameter** (cieľ = hrana FVG, stop pevný v bodoch), RR obchodu sa mení. Používateľ 5. 12. 2026: bez zmeny kódu; **priemerné RR obchodov sa meria na L a musí byť v 0,5–2,0, inak hypotéza neprejde (❌)**.

Rozpočet (§2, A17): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-fvgpolarity --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`). Roky 2019 a 2022 pomerne. WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A len kontrola (`--year-a`).

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica (žiadna sa nezmierňuje):
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L (C# port stratégia nemá);
- krok 3: ZAKLAD na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌;
- krok 4: ≥ 50 obchodov v **každom** roku L (§16) (neúplný rok pomerne), kandidát PF na L ≥ 1,25 a žiadny rok L pod 0,95;
  cieľ hľadania `break_even` (alebo PF a najhorší rok), nikdy WR;
- krok 5 plató: každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF, minimum
  ≥ 0,70; vyberá sa stred plató;
- krok 6 WF V2 18/6 na L (raz): `wf_pf_min` = 1,15, `wfe_min` = 0,5, `wf_positive_min` = 0,75;
- krok 7: `dsr_neff_min` = 0,95, `dsr_n_min` = 0,50 (N = N rodiny z `legacy-*.jsonl` + všetky pokusy tejto hypotézy),
  `pbo_max` = 0,20, `pf_haircut_min` = 1,10, `sortino_min` = 1,0 (z WF OOS); break-even ≥ 2× náklad §3;
- krok 8c: na L ES (`--other-market MNQ`), bodové polia prepočítané pomerom ATR ES/MNQ 0,239601 (krok 3a.5, ticky ES, zaokrúhlenie > 50 % zapísať), ostatné bez zmeny: PF ≥ 0,95, inak ❌;
- krok 8 trezor B MNQ (raz, zámok): t ≥ t_req pre k pri otvorení (dnes k0 = 165 → t_req ≈ 3,61; každá ďalšia
  otvorená hypotéza trhu ho zvyšuje), `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 /
  `vault_trades_green` = 200;
- krok 9 na L: 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily ATR(20): žiadny pod 0,90
  a žiadny nenesie > 60 % zisku;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí sviečky, ktorá FVG vytvorila (`entryOrderType` = market),
**bez** potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`tradeDirection` = both, `atrLen` = 14, `riskDollar` = 100, `tickDollarValue`, `legacyPineSizing` = false,
`minSlDistance` = 0, `leverage` = 1, `entryOrderType`, `entryConfirm`, `trendFilter`, `volFilter`, `spikeFilter`.
**Trailing ani zatvorenie na konci seansy stratégia nemá** (výstup SL / TP); nič sa nevypína.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Na brány a stav
to vplyv nemá, je to len označenie. Pri k ≈ 165 chce trezor B t ≈ 3,6 (PF ≳ 1,65 pri ~210 obchodoch) — realistický strop 🟡.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
