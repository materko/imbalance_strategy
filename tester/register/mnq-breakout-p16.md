# Hypotéza `mnq-breakout-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-breakout`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Breakout (zavretie za prvou 5m sviečkou NY open) na MNQ. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Prvá 5-minútová sviečka NY nesie informáciu z otvorenia; zavretie za jej hranou nesie intradenné momentum (myšlienka ORB).

## Zdroj
Zadanie bez Pine (`pine_path=None`), commit `2db3f4980` (20. 9. 2026).

## Domovský trh (krok 3a.6)
**MNQ (NAS100) — dôkaz z gitu:** commit `2db3f4980` pridal jediný profil `breakout/configs/nas100_dukascopy_3m.json`. Prahy v % / ATR.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. **Myšlienka ORB (81_C):** N = `breakout` 16 + ORB rodiny = **331 880** (ako `mnq-orb`, `legacy-*.jsonl`) + všetky pokusy `mnq-orb`, `es-breakout` a ORB hypotéz návrhu 102_B (`mnq-orb15`, `mnq-flashorb`, `mnq-vwaporb`, `mnq-onbiasorb`). Kľúč `breakout` je v `k0` trezoru B MNQ.
- N rodiny (§15): `legacy-orb`, `legacy-breakout`, `legacy-orb15`, `legacy-flashorb`, `legacy-vwaporb`, `legacy-onbiasorb`, `legacy-orbgap`, `legacy-ivb`
- Príbuzné hypotézy (§15): `mnq-orb`, `es-breakout`, `mnq-vwaporb`, `mnq-onbiasorb`, `mnq-orb15`, `mnq-flashorb`, `mgc-mtkorb`, `mnq-ivb`, `mnq-breakout`
- Myšlienka ORB vrátane `ivb` (104_A bod 3; prieraz IB 9:30–10:00 ≈ ORB, konzervatívne): N rodín = **445 107** + pokusy príbuzných ORB hypotéz. Príbuzná `mnq-orb` je ❌ (walk-forward 5. 12. 2026, commit 4f6cb2450) — táto hypotéza hľadá v blízkom priestore, výsledok to musí uniesť.

## Východisko (krok 3a.1)
`tradebot/strategies/breakout/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `breakout/configs/ZAKLAD_MNQ.json` 28e455e039cc8f868393135cbcb7442d0a3a821b; `breakout/config.py` blob d8a0f1bd2cb1b4f83a982dfb43f39ea585f52a8f; `breakout/engine.py` blob d18c609fd41e24912b2c1d253145ab7c6a545f07
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ + odchýlky):
1. `timeframe` {**3m**, 5m} (otváracia sviečka z informatívneho TF 5m);
2. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5);
3. `entryWindowMinutes` 30–180, krok 30 (**90**);
4. `minRangePct` 0,0–0,2, krok 0,05 (**0,0**);
5. `minClosePosPct` 0–75, krok 25 (**0**).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-breakout --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí prierazovej sviečky (`orderType` = market), bez IBS / pin bar, bez filtra trendu, volatility a špičky.

## Pevné parametre
`openingMinutes` 5, seansa 9:30–15:55, `orderType` = market, `breakBufferAtr` 0, `maxTradesPerDay` 1, `maxRangePct` 10, `useVolumeFilter` = false, `enableTrailing` = false, `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100
- `closeAtSessionEnd` = false — predvoľby testov „bez konca seansy“ (§0)

Sizing: SL (opačná hrana 5m sviečky) p50 93,5 $, p90 159 $, max 264 $ → 100 %.
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-142823-35b8fa` (MNQ 6–8/2020, 66 obchodov). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým pohľadom na dáta (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč `breakout` je v `k0` trezoru B MNQ (`vaults.json`) → aj preto najviac 🟡, ✅ len cez trezor C.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
