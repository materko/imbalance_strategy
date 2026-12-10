# Hypotéza `es-sigmaes-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `mnq-sigma-p16`, cenové polia prepočítané pre ES pomerom ZAKLAD (krok 3a.5); `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*SIGMA BREAKOUT 1.0 (ES) (kľúč `sigmaes`) na ES. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Zavretie za pásmom ref ± k × sigma (priemerný pohyb od open RTH v tej istej minúte za N dní) značí intradenné momentum; opačný prieraz pozíciu otočí.

## Zdroj
roboquant šablóna 4 (Sigma Breakout), port commit `ac6fc88e3` (31. 10. 2026), `sigma/config.py` r. 1–7.

## Domovský trh (krok 3a.6)
Kľúč `sigmaes` je kópia predlohy `sigma` pre jeden trh **ES** (krok 3a.8) — trh hlavičky = trh kópie; ceny v bodoch sú v ZAKLAD_ES kópie. Domovský trh predlohy podľa `mnq-sigma-p16`: **MNQ — dôkaz z gitu (§15.1):** `ac6fc88e3` dal kľúču `sigma` jediný profil `sigma/configs/mnq_databento_5m.json` (ES a MGC ako samostatné kópie `sigmaes`, `sigmamgc`). Šablóna trh neuvádza → bez bonusu (§15.2). Prahy v sigma / % → nič sa neprepočítava.

## Štúdie a výskumy
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`es-sigmaes-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Hypotéza nevychádza zo štúdie; štúdia trhu ES v §1 nie je uvedená v zdrojovej hlavičke.

## Východisko (krok 3a.1)
`tradebot/strategies/sigmaes/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu kľúča `sigmaes`), git blob `sigmaes/configs/ZAKLAD_ES.json` b2bc632daaf033b264d9326213cd1906e91b0b76; `sigmaes/config.py` blob 4f5119f396a52d69bbc87ca4f569b0c2e060130b.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES):
1. `timeframe` {3m, **5m**};
2. `nSigmaDays` 7–21, krok 7 (**14**);
3. `bandMult` 0,75–1,5, krok 0,25 (**1,0**);
4. `useVwap` {**false**, true};
5. `slPct` 0,05–0,25 pct, krok 0,05 (**0,25**; §18.2: horný kraj = 1000 $ na 1 kontrakt; v `mnq-sigma-p16`: 0,0–1,0 pct, krok 0,25 (**0**; 0 = poistka 10 %).)
Cieľ predloha nemá (výstup otočením alebo o 16:00) — RR nie je pole, pravidlo RR 0,5–2,0 sa nedá uplatniť a **pre túto hypotézu neplatí** (rozhodnutie 6. 12. 2026, 104_A bod 4); koniec seansy (`useCloseAtEnd`) ako jediný výstup okrem otočenia je prijatý.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis es-sigmaes-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status es-sigmaes-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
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
`useCloseAtEnd` = true **výslovne povolené** (§0, 3a.6): je to jediný výstup predlohy okrem otočenia — bez neho a pri `slPct` 0 by obchod nemal výstup. `fixedQty` = true, `legacyPineSizing` = false, `leverage` = 1. Odchýlky od ZAKLADu nie sú (ZAKLAD má `riskDollar` 500) — časť „## Odchýlky od ZAKLADu“ preto chýba.
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.
Hodnoty v bodoch v texte vyššie sú z `mnq-sigma-p16` (MNQ); pre ES platia hodnoty ZAKLAD_ES kľúča `sigmaes` (body prepočítané v kóde kópie, krok 3a.5).
Pre toto kolo (k17) platí časť „## Odchýlky od ZAKLADu“ nižšie (automat z nej robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `slPct` = 0.25 — §18.2, rozhodnutie používateľa 9. 12. 2026: 1 kontrakt ES: bod 50 $, najvyššie zavretie do dneška (114_C) 7897 (medián 3645,75); ZAKLAD 0 = poistka 10 % → 39485 $ na stope; 0,25 % → 987 $ ≤ 1000 $ (strop 0.253 %, krok 0,05); stratégia sa nemení, je to iná konfigurácia stopu (pokus do N)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime ES`.
