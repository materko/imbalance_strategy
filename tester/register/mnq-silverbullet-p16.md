# Hypotéza `mnq-silverbullet-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-silverbullet`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Silver Bullet 1.0 (ICT, okno 10–11 NY) na MNQ. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Kópie `silverbulleteur`, `silverbulletbtc` a predloha mali k 26. 11. 2026 v `dole` prázdny zoznam a v `strategies` nie sú (`39bdf1379:tester/webapp_vyber.json`); rozhodnutie používateľa 5. 12. 2026 (1).*

## Dôvod edge
V okne 10:00–11:00 NY cena často vyberie skoršiu likviditu dňa a prudko sa otočí; FVG po vybratí je stopa
inštitucionálneho toku a limitka na jeho hrane chytá pokračovanie obratu.

## Zdroj
ICT Silver Bullet, zadanie používateľa 17. 10. 2026 (obrázok pravidiel), commit `0ca92acbb`. Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu:** commit `0ca92acbb` pridal config s jediným profilom `silverbullet/configs/mnq_databento_5m.json`.
Prahy v ATR → nič sa neprepočítava.

## Štúdie a výskumy
- N rodiny (§15): `legacy-silverbullet`
- Príbuzné hypotézy (§15): `mnq-silverbullet`
Hypotéza nevychádza zo štúdie. N rodiny = 50 627 (`legacy-silverbullet.jsonl`). Kľúč `silverbullet` je v `k0` trezoru B MNQ (rodina trezor videla).

## Východisko (krok 3a.1)
`tradebot/strategies/silverbullet/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `silverbullet/configs/ZAKLAD_MNQ.json` c7624b4187f46c6055a1907f07f2d8e76d813106; `silverbullet/config.py` blob c7091c71144464a8140e711a36fd312a3d8c1d4a; `silverbullet/engine.py` blob abc99a1bee993fbb36989255f2fb69686d819818
(posledný commit config/engine 0ca92acbb). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {3m, **5m**};
2. `liqPivotLen` 2–6, krok 1 (**3**);
3. `fvgMinAtr` 0,0–0,4 atr, krok 0,1 (**0,1**);
4. `fvgMaxBars` 4–16, krok 2 (**10**);
5. `rrRatio` 1,0–2,0, krok 0,25 (**2,0**; `minRR` = 1,0 pevné, preto nie pod 1; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.).
Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-silverbullet --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky/rokov L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 50 627 + všetky pokusy tejto hypotézy), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k0 = 164 (k_eff MNQ zatiaľ necommitnuté → platí k); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: **limitka na hrane FVG** (`entryType` = limit, `entryLevel` = edge), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`sbStartH:M`–`sbEndH:M` = 10:00–11:00 NY, `minRR` = 1,0, `sweepReclaim`, `requireMss` z defaultu, `fixedQty` = true, `qty` = 1
(strop rizika sa pri pevnom počte neuplatní, sizing nezahadzuje), `useExitTime` = false, `leverage` = 1. Trailing nemá.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; pri `fixedQty` = true sa strop neuplatní, zapísané kvôli jednotnosti

Kontrolný beh sizingu 92_B nebol (`fixedQty` = true, sizing nič nezahadzuje); žiadny beh tejto rodiny pred hlavičkou v kole 92_B.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč
rodiny je v `k0` trezoru B MNQ (`vaults.json`, rodina trezor už videla, §1 „Dnešné stratégie“) → aj preto najviac 🟡,
✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
