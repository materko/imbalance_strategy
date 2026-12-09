# Hypotéza `6e-mtkzone`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-mtkzone-p16` pre trh 6E. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-mtkzone-p16`, stredy mriežky = ZAKLAD_6E (cenové polia prepočítané pomerom ZAKLAD_6E / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*`mtkzone` na 6E. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Zóny, z ktorých cena odišla impulzom s nárastom objemu, nesú nevyplnené objednávky; prvý návrat do zóny je vstup s krátkym stopom za ňou.

Na 6E sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-mtkzone-p16`).

## Zdroj
Pine „VP SD ZÓNY 50 — stratégia“ (10. 11. 2026, iCloud VOLUME-PROFILE, mimo repa), port commit `fbb139580`; postup `mtkzone/docs/VYSVETLIVKA.md`.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-mtkzone-p16`: **MNQ — dôkaz z gitu:** commit `fbb139580` pridal jediný profil `mtkzone/configs/mnq_databento_3m.json`. Prahy v ATR / tickoch MNQ.

**6E nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_6E` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_6E.

## Štúdie a výskumy
Prevzaté z `mnq-mtkzone-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. N rodiny = **57 183** (`legacy-mtkzone.jsonl`, kľúče mtkzone, mtkzoneeur, mtkzonenet). Kľúč je v `k0` trezoru B MNQ.
- N rodiny (§15): `legacy-mtkzone`
- Príbuzné hypotézy (§15): `mnq-mtkzone`, `mnq-mtkzone-p16`

## Východisko (krok 3a.1)
`tradebot/strategies/mtkzone/configs/ZAKLAD_6E.json` (predvolené hodnoty kódu, `_timeframe` 3m), commit c5cd4fca2,
git blob `mtkzone/configs/ZAKLAD_6E.json` 0bb647f9259cb3313b4a251e4fabc168295368a2; `mtkzone/config.py` blob 9c3727d3ddc2a9a10a13423fba7dc1f102c88e5c; `mtkzone/engine.py` blob f1b16cbdf126a214d59561229a9dbbcb526ad6ba
(posledný commit config/engine 5f1151638). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_6E + odchýlky):
1. `timeframe` {**3m**, 5m};
2. `minConf` 1–3, krok 1 (**2**);
3. `minScore` 20–60, krok 10 (**40**);
4. `impMult` 1,0–2,5, krok 0,5 (**1,5**);
5. `rrRatio` 0,5–2,0, krok 0,25 (**1,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
6e-mtkzone --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
6E (Databento `6e_databento`).

## Obdobie L
6E L 2016-01-03 – 2021-09-30 (§1; `--timerange 20160103-20211001`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2021-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2021 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (6 roky/rokov L → 4);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B 6E 2021-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): 6E nemá príbuzný trh v archíve (6B chýba) → automat 8c preskočí, najviac 🟡;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **limit na hranu zóny** (`useLimit` = true), bez IBS / pin bar (`useIBS` = false, `usePin` = false, `entryConfirm` = none), bez filtra trendu, volatility a špičky.

## Pevné parametre
Zdroje zón (`useZ1` 5m, `useClassic`, `usePeak`, `useVolSurge`), `useIBS`, `usePin` = false, `vwapMode` = off, `useSess` = false, `maxRiskTicks` = 0, `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `fixedQty` = false — rovnako ako `mnq-mtkzone-p16`: rozhodnutie používateľa 6

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Najviac 🟡: 8c na 6E chýba (6B nemáme); ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim 6E: iný (štvrťroky mimo IQR L 0.4715–0.6497 %: 2022Q2, 2022Q3, 2022Q4, 2023Q1, 2024Q1, 2024Q3, 2025Q1, 2025Q2; pokles B 17.4 % / L 14.7 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
