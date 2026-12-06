# Hypotéza `mnq-tmr-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-tmr`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*T-MEAN REVERSION (po červenom piatku long v pondelok, výstup v stredu) na MNQ. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Po červenom piatku sa index začiatkom týždňa vracia (krátkodobý návrat k priemeru).

## Zdroj
Port Rust `TMeanReversion` (roboquant šablóna 3), commit `ac6fc88e3` (31. 10. 2026).

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu:** commit `ac6fc88e3` pridal jediný profil `tmr/configs/mnq_databento_15m.json`.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **41 452** (`legacy-tmr.jsonl`, kľúče tmr, tmrbtc, tmres, tmrmgc, tmrmym). Kľúč je v `k0` trezoru B MNQ.
- N rodiny (§15): `legacy-tmr`
- Príbuzné hypotézy (§15): `mnq-tmr`

## Východisko (krok 3a.1)
`tradebot/strategies/tmr/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `tmr/configs/ZAKLAD_MNQ.json` ac9b41b0a5f077e29b6728931766ce52e96ab140; `tmr/config.py` blob 5b8736ccaef42b3ddd77615431055f9e91d2a605; `tmr/engine.py` blob 0cf0512a7a70e3436105a22646a8f4bb2a247b77
(posledný commit config/engine ac6fc88e3). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
3 voľné parametre (stred = ZAKLAD_MNQ + odchýlky):
1. `timeframe` {**15m**, 1h};
2. `exitDay` 2–4, krok 1 (**3**);
3. `requireRedFriday` {**true**, false}.
`entryHour` = 17 a `exitHour` = 20 (UTC) pevné. **Známa vada predlohy (104_A H1):** hodiny sú v UTC bez letného času, config
čas NY nevie → 17:00 UTC je 13:00 NY v lete a 12:00 NY v zime, 20:00 UTC je 16:00 / 15:00 NY. Ladenie hodín by volilo polovicu
roka, nie trh, preto sa neladia; výsledok nesie túto vadu.
Stop ani cieľ nie je (výstup časom = myšlienka) → RR nie je pole; pravidlo RR overí C. Voľné polia sú hodiny a dni — riziko „náhodnej hodiny“ (92_B), plató to musí ukázať.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-tmr --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 61 (`vaults.json`); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

**`fixedQty` = true ostáva (104_A bod 2, rozhodnutie 6. 12. 2026):** bez stopu (`stopPct` 0), výstup časom — riadenie rizikom 500 $ by dalo nedefinovaný počet kontraktov (0 alebo podlaha), preto 1 kontrakt; 500 $ na obchod tu neplatí doslova.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`entryDay` = 1, `entryMinute`, `exitMinute` = 0, `checkMarketHours` = false, `stopPct` = 0, `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu nie sú (ZAKLAD už spĺňa riziko 500 $, bez trailingu a konca seansy) — časť „## Odchýlky od ZAKLADu“ preto chýba.
Sizing: `fixedQty` = true (ZAKLAD) → 1 kontrakt, strop `riskDollar` sa neuplatní a nič nezahodí (ako `mnq-silverbullet`); SL × hodnota bodu je informácia. Bez stopu R nie je definované — krok 9 a RR overí C.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): nebol (bez stopu nie je čo merať). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým pohľadom na dáta (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč `tmr` je v `k0` trezoru B MNQ (`vaults.json`) → aj preto najviac 🟡, ✅ len cez trezor C. **Očakávané ⏳:** ~23 obchodov/rok (len po červenom piatku, 92_B), aj bez filtra ~50 → priemer ≥ 75/rok L nedosiahne; výnimka (≥ 150 v trezore) je nedosiahnuteľná, preto nie je.

**Očakávané ⏳ (104_A bod 7):** pri ZAKLADe ~23 obchodov/rok < 50 (krok 4, §16); používateľ chce výsledok vidieť, preto sa zadá.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
