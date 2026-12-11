# Hypotéza `es-noaes-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `mnq-noa-p16`, cenové polia prepočítané pre ES pomerom ZAKLAD (krok 3a.5); `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NOA 1.0 (ES) (kľúč `noaes`) na ES. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Únik ceny z pásma bežného šumu (priemerný pohyb od open v tej istej minúte za N dní) značí nerovnováhu dopytu, ktorá intradenne pokračuje (momentum; Zarattini–Aziz–Barbon 2024, Concretum, SPY).

## Zdroj
Práca Zarattini, Aziz, Barbon (2024) „Beat the Market…“ (SPY), port commit `ba5b5c371` (16. 10. 2026), `noa/config.py` r. 1–12.

## Domovský trh (krok 3a.6)
Kľúč `noaes` je kópia predlohy `noa` pre jeden trh **ES** (krok 3a.8) — trh hlavičky = trh kópie; ceny v bodoch sú v ZAKLAD_ES kópie. Domovský trh predlohy podľa `mnq-noa-p16`: **MNQ — dôkaz z gitu (§15.1):** `ba5b5c371` pridal len profily `noa/configs/mnq_databento_1m.json` a `…_5m.json`. Zdroj práce je SPY (S&P 500) → ES je samostatná hypotéza `es-noa` (104_A bod 5). Prahy v % → nič sa neprepočítava.

## Štúdie a výskumy
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`es-noaes-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Hypotéza nevychádza zo štúdie; štúdia trhu ES v §1 nie je uvedená v zdrojovej hlavičke.

## Východisko (krok 3a.1)
`tradebot/strategies/noaes/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu kľúča `noaes`), git blob `noaes/configs/ZAKLAD_ES.json` 5fcee172acf7c22632383f936f14397cc8801506; `noaes/config.py` blob 4da3e3ababccababccd1f800298ba30285d096c8.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {3m, **5m**} (`checkEvery` musí byť násobkom TF);
2. `lookbackDays` 7–21, krok 7 (**14**);
3. `volMult` 0,8–1,4, krok 0,1 (**1,0**);
4. `checkEvery` {15, **30**, 60};
5. `hardStopPct` 0,05–0,25 pct, krok 0,05 (**0,25**; §18.2: horný kraj = 1000 $ na 1 kontrakt; v `mnq-noa-p16`: 0,5–1,25 pct, krok 0,25 (**1,0**; jediný pevný stop, 1 % ≈ 80–168 b MNQ na L; horný kraj 1,25, aby 1 kontrakt pri `fixedQty` = false neprekročil 500 $).)
Cieľ (TP) predloha nemá — výstup len na kontrolách pod/nad hranicou pásma; RR nie je pole, pravidlo RR 0,5–2,0 sa tu nedá uplatniť a **pre túto hypotézu neplatí** (rozhodnutie 6. 12. 2026, 104_A bod 4); koniec seansy 16:00 ako jediný výstup okrem pásma je prijatý (Concretum je intradenná z definície). `maxTradesPerDay` 10 a `lastEntryMin` 360 pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis es-noaes-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

Zmienky o 500 $ / 250 $ / `riskDollar` v texte mriežky sú z predošlého kola; pri teste platí 1000 $ na obchod (§17) — rozsahy sa tým nemenia.

## Trhy
ES (Databento `es_databento`).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status es-noaes-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = len pokusy tejto
  hypotézy — bez rodín, rozhodnutie používateľa 10. 12. 2026), PBO, haircut, break-even (≥ 2× náklad §3), test proti
  náhode, Sortino;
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
`gapAdjust` = true, `lastEntryMin` = 360, `maxTradesPerDay` = 10, `tradeDirection` = Both, `weekdaysOnly` = true, `fixedQty` = false (odchýlka, veľkosť z `riskDollar` 500 $), `legacyPineSizing` = false, `leverage` = 1. Koniec seansy 16:00 NY je v kóde bez prepínača (`noa/engine.py` r. 126, C# `NoaEngine.cs` r. 228) — hlavička ho **výslovne povoľuje** ako logiku hypotézy (§0, 3a.6), lebo predloha iný výstup okrem kontroly pásma nemá.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.
Hodnoty v bodoch v texte vyššie sú z `mnq-noa-p16` (MNQ); pre ES platia hodnoty ZAKLAD_ES kľúča `noaes` (body prepočítané v kóde kópie, krok 3a.5).
Pre toto kolo (k17) platí časť „## Odchýlky od ZAKLADu“ nižšie (automat z nej robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `trailVwap` = false — predvoľby testov „bez trailingu“ (§0, 3a.6): výstup cez VWAP je posúvaný stop; ostáva výstup pod/nad hranicou pásma
- `hardStopPct` = 0.25 — §18.2, rozhodnutie používateľa 9. 12. 2026: 1 kontrakt ES: bod 50 $, najvyššie zavretie do dneška (114_C) 7897 (medián 3645,75); ZAKLAD 1 % → 3948 $ na stope; 0,25 % → 987 $ ≤ 1000 $ (strop 0.253 %, krok 0,05); stratégia sa nemení, je to iná konfigurácia stopu (pokus do N)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime ES`.
