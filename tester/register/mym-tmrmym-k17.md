# Hypotéza `mym-tmrmym-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `mnq-tmr-p16`, cenové polia prepočítané pre MYM pomerom ZAKLAD (krok 3a.5); `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*T-MEAN REVERSION 1.0 (MYM) (kľúč `tmrmym`) na MYM. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Po červenom piatku sa index začiatkom týždňa vracia (krátkodobý návrat k priemeru).

## Zdroj
Port Rust `TMeanReversion` (roboquant šablóna 3), commit `ac6fc88e3` (31. 10. 2026).

## Domovský trh (krok 3a.6)
Kľúč `tmrmym` je kópia predlohy `tmr` pre jeden trh **MYM** (krok 3a.8) — trh hlavičky = trh kópie; ceny v bodoch sú v ZAKLAD_MYM kópie. Domovský trh predlohy podľa `mnq-tmr-p16`: **MNQ — dôkaz z gitu:** commit `ac6fc88e3` pridal jediný profil `tmr/configs/mnq_databento_15m.json`.

## Štúdie a výskumy
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`mym-tmrmym-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Hypotéza nevychádza zo štúdie; štúdia trhu MYM v §1 nie je uvedená v zdrojovej hlavičke.

## Východisko (krok 3a.1)
`tradebot/strategies/tmrmym/configs/ZAKLAD_MYM.json` (predvolené hodnoty kódu kľúča `tmrmym`), git blob `tmrmym/configs/ZAKLAD_MYM.json` 32eccf4a9a3c191601af84016d0b1eedd216495f; `tmrmym/config.py` blob c7854798e2ea5bc277b1aa194e60ad9f825ec4e8.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
3 voľné parametre (stred = ZAKLAD_MYM + odchýlky):
1. `timeframe` {**15m**, 1h};
2. `exitDay` 2–4, krok 1 (**3**);
3. `requireRedFriday` {**true**, false}.
`entryHour` = 17 a `exitHour` = 20 (UTC) pevné. **Známa vada predlohy (104_A H1):** hodiny sú v UTC bez letného času, config
čas NY nevie → 17:00 UTC je 13:00 NY v lete a 12:00 NY v zime, 20:00 UTC je 16:00 / 15:00 NY. Ladenie hodín by volilo polovicu
roka, nie trh, preto sa neladia; výsledok nesie túto vadu.
Stop ani cieľ nie je (výstup časom = myšlienka) → RR nie je pole; pravidlo RR overí C. Voľné polia sú hodiny a dni — riziko „náhodnej hodiny“ (92_B), plató to musí ukázať.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis mym-tmrmym-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MYM (Databento `mym_databento`).

## Obdobie L
MYM L 2019-06-02 – 2022-09-30 (§1; `--timerange 20190602-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status mym-tmrmym-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2019 (7 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 rokov L → 3);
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
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.
Hodnoty v bodoch v texte vyššie sú z `mnq-tmr-p16` (MNQ); pre MYM platia hodnoty ZAKLAD_MYM kľúča `tmrmym` (body prepočítané v kóde kópie, krok 3a.5).
Pre toto kolo (k17) platí časť „## Odchýlky od ZAKLADu“ nižšie (automat z nej robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `stopPct` = 3.5 — §18.2, rozhodnutie používateľa 9. 12. 2026: 1 kontrakt MYM: bod 0,5 $, najvyššie zavretie do dneška (114_C) 54872 (medián 34616); ZAKLAD 0 = poistka 10 % → 2744 $ na stope; 3,5 % → 960 $ ≤ 1000 $ (strop 3.645 %, krok 0,25); stratégia sa nemení, je to iná konfigurácia stopu (pokus do N)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú, s poznámkou **„najviac 🟡: kľúč je v `k0` trezoru B MYM (trezor ho videl, §1)“**; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim MYM: iný (štvrťroky mimo IQR L 0.8651–1.6168 %: 2022Q4, 2023Q3, 2024Q1, 2024Q4; pokles B 17.6 % / L 38.2 %; tester.register regime 2026-12-08)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime MYM`.
