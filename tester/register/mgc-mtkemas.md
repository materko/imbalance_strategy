# Hypotéza `mgc-mtkemas`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-mtkemas-p16` pre trh MGC. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-mtkemas-p16`, stredy mriežky = ZAKLAD_MGC (cenové polia prepočítané pomerom ZAKLAD_MGC / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*`mtkemas` na MGC. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Na 1h–4h kríženie priemerov zachytí trend indexu; long only, výstup na opačný signál alebo stop v ATR.

Na MGC sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-mtkemas-p16`).

## Zdroj
Štúdia KLZAKY (Mac mini 25. 11. 2026, iCloud KLZAKY-STUDIA, ~500 000 nastavení), commit `2b925dcc5`.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-mtkemas-p16`: **MNQ — dôkaz z gitu:** commit `2b925dcc5` pridal profily `mtkemas/configs/mnq_databento_{30m,4h,4h_ema5_13}.json` (len MNQ).

**MGC nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_MGC` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_MGC.

## Štúdie a výskumy
Prevzaté z `mnq-mtkemas-p16` (údaje o trezore v nich platia pre trh predlohy): **Zo štúdie** (KLZAKY 25. 11. 2026, MNQ/MGC/ES/MYM/BTC — videla L, trezor B aj rok A; verdikt ⏳ „ostáva C“) → **§15 (rozhodnutie používateľa 6. 12. 2026: všetky stratégie sa ladia):** rodina ide ako hypotéza s ladením od ZAKLAD_MNQ. N rodiny = **16** (`legacy-mtkemas.jsonl`) + štúdia (~500 000 nastavení, DSR berie N z registra). Kľúč je v `k0` trezoru B MNQ.
- N rodiny (§15): `legacy-mtkemas`
- Príbuzné hypotézy (§15): `mnq-mtkemas`, `mnq-mtkemas-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/mtkemas/configs/ZAKLAD_MGC.json` (predvolené hodnoty kódu, `_timeframe` 4h), commit c5cd4fca2,
git blob `mtkemas/configs/ZAKLAD_MGC.json` b6b50ef6ef41511fe9b6e4cbea64d045eb5e7f52; `mtkemas/config.py` blob 60f884df4ae166973d7f5fbb90c0ba61937ad51f; `mtkemas/engine.py` blob ad3f830da99b2cbc2faf0aaa76f1caa62cb10dd8
(posledný commit config/engine 2b925dcc5). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MGC + odchýlky):
1. `timeframe` {1h, 2h, **4h**};
2. `maType` {ema, sma};
3. `fastLen` {5, 9, 12} (horný kraj 12, nie 13: s `slowLen` ≥ 13 je vždy `fastLen` < `slowLen` — väzbu nerovnosti automat nevie, 104_A bod 6);
4. `slowLen` {13, 21, 34};
5. `slAtr` 1,0–2,0, krok 0,5 (**1,5**).
Cieľ nie je (`rrTarget` 0, výstup signálom) → RR nie je pole; pravidlo RR 0,5–2,0 overí C z obchodov kandidáta.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mgc-mtkemas --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MGC (Databento `mgc_databento`).

## Obdobie L
MGC L 2023-01-01 – 2025-09-03 (§1; `--timerange 20230101-20250904`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2020-01-01 – 2022-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (3 roky/rokov L → 2);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MGC 2020-01-01 – 2022-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): MGC nemá príbuzný trh v archíve (SI chýba) → automat 8c preskočí, najviac 🟡;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`signalMode` = cross, `tradeDirection` = Long only, `exitOnSignal` = true, `rrTarget` = 0, `beAtR` = 0, `trailFromR` = 0, `riskDollar` = 500 (ZAKLAD), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `trailAtr` = 0 — rovnako ako `mnq-mtkemas-p16`: predvoľby testov „bez trailingu“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Najviac 🟡: trezor B MGC už otvorili SPRÁVY a 8c na MGC chýba (SI nemáme); ✅ len cez trezor C.

## Iný režim
- režim MGC: iný (štvrťroky mimo IQR L 1.1213–1.2651 %: 2020Q2, 2020Q3, 2020Q4, 2021Q1, 2021Q3, 2021Q4, 2022Q1, 2022Q2, 2022Q4; pokles B 21.6 % / L 10.9 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
