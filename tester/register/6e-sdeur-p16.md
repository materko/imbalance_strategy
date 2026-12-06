# Hypotéza `6e-sdeur-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `6e-sdeur`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*SD ZÓNY EURUSD (kvalitné supply/demand zóny, limitka pri prvom návrate) na 6E. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Signifikantné zóny, z ktorých cena odišla impulzom, nesú nevyplnené objednávky; prvý návrat v Londýne je vstup so stopom za zónou.

## Zdroj
Zadanie používateľa 26. 10. 2026 (Euro FX futures 6E), commit `a0be4159f`.

## Domovský trh (krok 3a.6)
**6E — dôkaz z gitu a zadania:** commit `a0be4159f` pridal jediný profil `sdeur/configs/eurusd_6e_5m.json`; zadanie „Euro FX futures 6E“.

## Štúdie a výskumy
**Zo štúdie** (§1 „Vylúčené: sdeur (výskum 2011–2026)“ — výskum videl L, trezor B aj rok A) → **§15 (rozhodnutie používateľa 6. 12. 2026: všetky stratégie sa ladia):** rodina ide ako hypotéza s ladením od ZAKLAD_6E. N rodiny = **63 340** (`legacy-sdeur.jsonl`, kľúče sdeur, sdeurnet) + výskum. Kľúč je v `k0` trezoru B 6E.
- N rodiny (§15): `legacy-sdeur`
- Príbuzné hypotézy (§15): `6e-sdeur`

## Východisko (krok 3a.1)
`tradebot/strategies/sdeur/configs/ZAKLAD_6E.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `sdeur/configs/ZAKLAD_6E.json` 54343888abf5106b2c96d738e1458efedf8fc66c; `sdeur/config.py` blob 35c7f7bfe10f709ef95358389ec4806baf85c438; `sdeur/engine.py` blob 479a3ae7a0f35dea9789c323a1008cdb033d6b17
(posledný commit config/engine c0ebaf9c3). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_6E + odchýlky):
1. `timeframe` {3m, **5m**};
2. `zoneTF` {30, **60**, 120};
3. `depMin` 0,5–1,5 atr, krok 0,25 (**1,0**);
4. `slBuffer` 0,0–0,5 atr, krok 0,25 (**0,25**);
5. `rrRatio` 1,0–2,0, krok 0,25 (**1,5**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5; zadanie 1:1 až 1:3).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
6e-sdeur --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
6E (Databento `6e_databento`).

## Obdobie L
6E L 2016-01-03 – 2021-09-30 (§1; `--timerange 20160103-20211001`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2021-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2021 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (6 rokov L → 4);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B 6E 2021-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 68 (`vaults.json`); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): 6E nemá príbuzný trh v archíve (6B chýba) → automat 8c preskočí, najviac 🟡;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **limit na hrane zóny** podľa zadania (`entryDepthPct` 0), bez IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky.

## Pevné parametre
`useFormWindow` 18–2, vstupy 2:00–11:00, `baseMaxBars` 4, `baseMax` 3, `maxHoldHours` 48 (časový stop zdroja), `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu nie sú (ZAKLAD už spĺňa riziko 500 $, bez trailingu a konca seansy) — časť „## Odchýlky od ZAKLADu“ preto chýba.
Sizing: ZAKLAD má `riskDollar` = 500; SL za zónou p50 156 $, p90 256 $, max 725 $ → prežije ~97 % (63/65).
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-142736-93dbc5` (6E 1–5/2019, 65 obchodov). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým pohľadom na dáta (A15).

## Označenie výsledkov
Najviac 🟡: výskum sdeur videl trezor B aj rok A (§1 ho vylúčil, §15 púšťa) a kľúč je v `k0` trezoru B 6E; ✅ len cez trezor C. 8c preskočené (6B chýba).

## Iný režim
- režim 6E: iný (štvrťroky mimo IQR L 0.4715–0.6497 %: 2022Q2, 2022Q3, 2022Q4, 2023Q1, 2024Q1, 2024Q3, 2025Q1, 2025Q2; pokles B 17.4 % / L 14.7 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
