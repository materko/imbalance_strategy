# Hypotéza `mgc-scalp3ma`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `6e-scalp3ma-p16` pre trh MGC. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `6e-scalp3ma-p16`, stredy mriežky = ZAKLAD_MGC (cenové polia prepočítané pomerom ZAKLAD_MGC / ZAKLAD_6E). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*`scalp3ma` na MGC. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Tri kĺzavé priemery určia smer, RSI a fraktál pullbacku dajú vstup v smere trendu po krátkej korekcii; malý stop
za fraktálom / v ATR a RR cieľ zbierajú pokračovanie trendu.

Na MGC sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `6e-scalp3ma-p16`).

## Zdroj
Video Money Knowledge (EURUSD, stop 5 pipov), commit `711c335af` (2. 10. 2026). Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `6e-scalp3ma-p16`: **6E (EURUSD) — dôkaz áno (video + git):** `scalp3ma/config.py` r. 13 „Video ukazuje EURUSD a hovorí o pipoch“, `slPoints`

**MGC nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_MGC` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_MGC.

## Štúdie a výskumy
Prevzaté z `6e-scalp3ma-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie; 6E videl EUR-PRIESKUM. N rodiny = 92 (`legacy-scalp3ma.jsonl`). Kľúče `scalp3ma`,
`scalp3mamgc` sú v `k0` trezoru B 6E.
- N rodiny (§15): `legacy-scalp3ma`
- Príbuzné hypotézy (§15): `6e-scalp3ma`, `6e-scalp3ma-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/scalp3ma/configs/ZAKLAD_MGC.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `scalp3ma/configs/ZAKLAD_MGC.json` 4046a52ea1f6467c2846b5c0d3c71ac42c08a632; `scalp3ma/config.py` blob 762ae99c3e3650c9c5cb847d246bbb3096a24565; `scalp3ma/engine.py` blob 7e04706841e1614ff5168f7d558d1e499d5985a4
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MGC):
1. `timeframe` {**5m**, 15m};
2. `slMode` {points, atr, fractal};
3. `slAtr` 0,5–1,5 atr, krok 0,25 (**1,0**);
4. `rrRatio` 1,0–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5; dolná hranica 1,0 zvolená vopred (stred 2,0 zo ZAKLADu/zdroja, 5 hodnôt po 0,25), nie z výsledku (96_A N6));
5. `fractalSide` {pullback, trend, any}.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mgc-scalp3ma --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
Dĺžky priemerov, RSI, `requireMaOrder`, `rsiExit` = true (signálový výstup zo zdroja), `maxTradesPerDay` = 1, `slPoints` =
2,2 abs (ZAKLAD_MGC) (len pri `slMode` = points), `slBufferAtr` = 0,1 atr, `tradeEndH` = 16, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `beAtR` = 0 — rovnako ako `6e-scalp3ma-p16`: posun stopu na vstup po 1 R je trailing, predvoľby „bez trailingu“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Najviac 🟡: trezor B MGC už otvorili SPRÁVY a 8c na MGC chýba (SI nemáme); ✅ len cez trezor C.

## Iný režim
- režim MGC: iný (štvrťroky mimo IQR L 1.1213–1.2651 %: 2020Q2, 2020Q3, 2020Q4, 2021Q1, 2021Q3, 2021Q4, 2022Q1, 2022Q2, 2022Q4; pokles B 21.6 % / L 10.9 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
